from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .db import connect, init_db
from .extract import (
    ExtractionError,
    extract_pdf_file,
    extract_text_file,
    merge_extracted,
    parse_date,
    parse_money_to_cents,
)
from .paths import DB_PATH, INPUT_DIR, ORIGINALS_DIR


WAITING_REVIEW = "comprovante recebido — aguardando conferência"


def now_iso() -> str:
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def file_hash(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def group_name(path: Path) -> str:
    return path.name.split("__", 1)[0]


def original_name(path: Path) -> str:
    prefix, separator, name = path.name.partition("__")
    return name if separator and prefix.startswith("tg-") else path.name


def preserve_original(source: Path, originals_dir: Path, digest: str) -> Path:
    originals_dir.mkdir(parents=True, exist_ok=True)
    destination = originals_dir / source.name
    if destination.exists():
        if file_hash(destination) == digest:
            return destination
        destination = originals_dir / f"{source.stem}-{digest[:8]}{source.suffix}"
    shutil.copy2(source, destination)
    return destination


@dataclass
class Summary:
    files_found: int = 0
    new_documents: int = 0
    repeated_documents: int = 0
    launches_created: int = 0
    pending_created: int = 0
    groups_skipped: int = 0

    def as_text(self) -> str:
        return (
            f"Arquivos encontrados: {self.files_found}\n"
            f"Documentos novos: {self.new_documents}\n"
            f"Documentos já conhecidos/cópias: {self.repeated_documents}\n"
            f"Lançamentos criados: {self.launches_created}\n"
            f"Pendências criadas ou atualizadas: {self.pending_created}\n"
            f"Grupos ignorados por já terem sido processados: {self.groups_skipped}"
        )


def _register_document(
    connection: sqlite3.Connection,
    path: Path,
    preserved: Path,
    digest: str,
    group: str,
) -> tuple[int, bool]:
    existing = connection.execute(
        "SELECT id FROM documentos WHERE hash_sha256 = ?", (digest,)
    ).fetchone()
    if existing:
        connection.execute(
            """
            INSERT OR IGNORE INTO historico_processamento
                (documento_id, evento, detalhes, criado_em)
            VALUES (?, 'conteúdo repetido', ?, ?)
            """,
            (existing["id"], original_name(path), now_iso()),
        )
        return existing["id"], False
    cursor = connection.execute(
        """
        INSERT INTO documentos
            (nome_original, caminho_original, hash_sha256, tipo, grupo, recebido_em, status)
        VALUES (?, ?, ?, ?, ?, ?, 'recebido')
        """,
        (
            original_name(path),
            str(preserved),
            digest,
            "pdf" if path.suffix.lower() == ".pdf" else "texto",
            group,
            now_iso(),
        ),
    )
    return int(cursor.lastrowid), True


def _identify_client(connection: sqlite3.Connection, raw: str | None) -> str | None:
    if not raw:
        return None
    value = raw.strip()
    row = connection.execute(
        "SELECT codigo FROM clientes WHERE codigo = ? COLLATE NOCASE", (value,)
    ).fetchone()
    if row:
        return row["codigo"]
    rows = connection.execute(
        "SELECT codigo FROM clientes WHERE nome = ? COLLATE NOCASE", (value,)
    ).fetchall()
    return rows[0]["codigo"] if len(rows) == 1 else None


def validate_data(
    connection: sqlite3.Connection, data: dict[str, str]
) -> tuple[dict[str, object], list[str]]:
    errors: list[str] = []
    client_code = _identify_client(connection, data.get("cliente"))
    if not data.get("cliente"):
        errors.append("cliente ausente")
    elif client_code is None:
        errors.append("cliente desconhecido ou ambíguo")

    cents: int | None = None
    try:
        cents = parse_money_to_cents(data.get("valor", ""))
    except ValueError as error:
        errors.append(str(error))

    payment_date: str | None = None
    if not data.get("data"):
        errors.append("data de pagamento ausente")
    else:
        try:
            payment_date = parse_date(data["data"])
        except ValueError as error:
            errors.append(str(error))

    if not data.get("forma"):
        errors.append("forma de pagamento ausente")

    transaction_id = data.get("transacao") or None
    if transaction_id:
        existing = connection.execute(
            "SELECT id FROM lancamentos WHERE transacao_id = ?", (transaction_id,)
        ).fetchone()
        if existing:
            errors.append("possível duplicação: identificador de transação já utilizado")

    validated = {
        "cliente_codigo": client_code,
        "venda_codigo": data.get("pedido") or None,
        "data_pagamento": payment_date,
        "valor_centavos": cents,
        "forma_pagamento": data.get("forma"),
        "transacao_id": transaction_id,
    }
    return validated, errors


def _save_pending(
    connection: sqlite3.Connection,
    key: str,
    document_id: int,
    origin: str,
    group: str,
    data: dict[str, str],
    reasons: list[str],
) -> None:
    timestamp = now_iso()
    connection.execute(
        """
        INSERT INTO pendencias
            (chave_unica, documento_id, origem, grupo, dados_json, motivo,
             situacao, criada_em, atualizada_em)
        VALUES (?, ?, ?, ?, ?, ?, 'aberta', ?, ?)
        ON CONFLICT(chave_unica) DO UPDATE SET
            dados_json = excluded.dados_json,
            motivo = excluded.motivo,
            atualizada_em = excluded.atualizada_em
        WHERE pendencias.situacao = 'aberta'
        """,
        (
            key,
            document_id,
            origin,
            group,
            json.dumps(data, ensure_ascii=False, sort_keys=True),
            "; ".join(sorted(set(reasons))),
            timestamp,
            timestamp,
        ),
    )
    connection.execute(
        "UPDATE documentos SET status = 'pendente' WHERE id = ?", (document_id,)
    )


def _save_launch(
    connection: sqlite3.Connection,
    validated: dict[str, object],
    document_id: int,
    origin: str,
) -> None:
    connection.execute(
        """
        INSERT INTO lancamentos
            (cliente_codigo, venda_codigo, data_pagamento, valor_centavos,
             forma_pagamento, transacao_id, documento_id, origem,
             processado_em, situacao)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            validated["cliente_codigo"],
            validated["venda_codigo"],
            validated["data_pagamento"],
            validated["valor_centavos"],
            validated["forma_pagamento"],
            validated["transacao_id"],
            document_id,
            origin,
            now_iso(),
            WAITING_REVIEW,
        ),
    )
    connection.execute(
        "UPDATE documentos SET status = 'lançamento criado' WHERE id = ?", (document_id,)
    )


def process_input(
    input_dir: Path = INPUT_DIR,
    originals_dir: Path = ORIGINALS_DIR,
    db_path: Path = DB_PATH,
    only_group: str | None = None,
) -> Summary:
    init_db(db_path)
    files = sorted(
        path
        for path in input_dir.glob("*")
        if path.is_file() and path.suffix.lower() in {".txt", ".pdf"}
        and (only_group is None or group_name(path) == only_group)
    )
    groups: dict[str, list[Path]] = {}
    for path in files:
        groups.setdefault(group_name(path), []).append(path)

    summary = Summary(files_found=len(files))
    with connect(db_path) as connection:
        for group, group_files in sorted(groups.items()):
            with connection:
                registered: list[tuple[Path, str, int, bool]] = []
                for path in group_files:
                    digest = file_hash(path)
                    preserved = preserve_original(path, originals_dir, digest)
                    document_id, is_new = _register_document(
                        connection, path, preserved, digest, group
                    )
                    registered.append((path, digest, document_id, is_new))
                    if is_new:
                        summary.new_documents += 1
                    else:
                        summary.repeated_documents += 1

                if not any(item[3] for item in registered):
                    summary.groups_skipped += 1
                    continue

                parts: list[dict[str, str]] = []
                reasons: list[str] = []
                for path, _, _, _ in registered:
                    try:
                        parts.append(
                            extract_pdf_file(path)
                            if path.suffix.lower() == ".pdf"
                            else extract_text_file(path)
                        )
                    except (ExtractionError, OSError, ValueError) as error:
                        reasons.append(f"{original_name(path)}: {error}")

                merged, conflicts = merge_extracted(parts)
                reasons.extend(conflicts)
                validated, validation_errors = validate_data(connection, merged)
                reasons.extend(validation_errors)

                origin = ", ".join(original_name(path) for path in group_files)
                primary_id = next(
                    (
                        item[2]
                        for item in registered
                        if item[0].suffix.lower() == ".pdf"
                    ),
                    registered[0][2],
                )
                signature = hashlib.sha256(
                    "|".join(sorted({item[1] for item in registered})).encode("ascii")
                ).hexdigest()
                if reasons:
                    _save_pending(
                        connection,
                        signature,
                        primary_id,
                        origin,
                        group,
                        merged,
                        reasons,
                    )
                    summary.pending_created += 1
                else:
                    _save_launch(connection, validated, primary_id, origin)
                    summary.launches_created += 1
    return summary


def list_pending(db_path: Path = DB_PATH) -> list[sqlite3.Row]:
    init_db(db_path)
    with connect(db_path) as connection:
        return connection.execute(
            """
            SELECT id, origem, dados_json, motivo, situacao, criada_em
            FROM pendencias
            WHERE situacao = 'aberta'
            ORDER BY id
            """
        ).fetchall()


def discard_pending(
    pending_id: int,
    reason: str | None = None,
    db_path: Path = DB_PATH,
) -> tuple[bool, str]:
    init_db(db_path)
    reason = (reason or "descartada pelo operador").strip()
    if not reason:
        return False, "Informe um motivo para o descarte."
    with connect(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM pendencias WHERE id = ? AND situacao = 'aberta'",
            (pending_id,),
        ).fetchone()
        if row is None:
            return False, "Pendência aberta não encontrada."
        timestamp = now_iso()
        connection.execute(
            """
            UPDATE pendencias
            SET situacao = 'descartada', atualizada_em = ?
            WHERE id = ?
            """,
            (timestamp, pending_id),
        )
        connection.execute(
            "UPDATE documentos SET status = 'pendência descartada' WHERE id = ?",
            (row["documento_id"],),
        )
        connection.execute(
            """
            INSERT INTO historico_processamento
                (documento_id, evento, detalhes, criado_em)
            VALUES (?, 'pendência descartada', ?, ?)
            """,
            (row["documento_id"], reason, timestamp),
        )
    return True, "Pendência descartada; o arquivo original foi preservado."


def correct_pending(
    pending_id: int,
    corrections: dict[str, str | None],
    db_path: Path = DB_PATH,
) -> tuple[bool, str]:
    init_db(db_path)
    with connect(db_path) as connection:
        row = connection.execute(
            "SELECT * FROM pendencias WHERE id = ? AND situacao = 'aberta'",
            (pending_id,),
        ).fetchone()
        if row is None:
            return False, "Pendência aberta não encontrada."
        data = json.loads(row["dados_json"])
        for field, value in corrections.items():
            if value is not None:
                if value == "":
                    data.pop(field, None)
                else:
                    data[field] = value
        validated, errors = validate_data(connection, data)
        if errors:
            connection.execute(
                """
                UPDATE pendencias
                SET dados_json = ?, motivo = ?, atualizada_em = ?
                WHERE id = ?
                """,
                (
                    json.dumps(data, ensure_ascii=False, sort_keys=True),
                    "; ".join(errors),
                    now_iso(),
                    pending_id,
                ),
            )
            return False, "; ".join(errors)
        _save_launch(connection, validated, row["documento_id"], row["origem"])
        connection.execute(
            """
            UPDATE pendencias
            SET dados_json = ?, situacao = 'resolvida', atualizada_em = ?
            WHERE id = ?
            """,
            (
                json.dumps(data, ensure_ascii=False, sort_keys=True),
                now_iso(),
                pending_id,
            ),
        )
        return True, "Pendência corrigida e lançamento criado."
