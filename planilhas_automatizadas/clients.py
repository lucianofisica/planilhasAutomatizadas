from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

from .db import connect, init_db
from .paths import DB_PATH


def _normalized(code: str, name: str) -> tuple[str, str]:
    code = code.strip().upper()
    name = " ".join(name.split())
    if not code:
        raise ValueError("Código do cliente não informado.")
    if not name:
        raise ValueError("Nome do cliente não informado.")
    return code, name


def _save(connection: sqlite3.Connection, code: str, name: str) -> str:
    code, name = _normalized(code, name)
    owner = connection.execute(
        "SELECT codigo FROM clientes WHERE nome = ? COLLATE NOCASE", (name,)
    ).fetchone()
    if owner and owner["codigo"].upper() != code:
        raise ValueError(f"Nome já cadastrado no cliente {owner['codigo']}.")
    existing = connection.execute(
        "SELECT nome FROM clientes WHERE codigo = ? COLLATE NOCASE", (code,)
    ).fetchone()
    if existing is None:
        connection.execute(
            "INSERT INTO clientes(codigo, nome) VALUES (?, ?)", (code, name)
        )
        return "cadastrado"
    if existing["nome"] == name:
        return "inalterado"
    connection.execute(
        "UPDATE clientes SET nome = ? WHERE codigo = ? COLLATE NOCASE", (name, code)
    )
    return "atualizado"


def list_clients(db_path: Path = DB_PATH) -> list[sqlite3.Row]:
    init_db(db_path)
    with connect(db_path) as connection:
        return connection.execute(
            "SELECT codigo, nome FROM clientes ORDER BY codigo COLLATE NOCASE"
        ).fetchall()


def save_client(code: str, name: str, db_path: Path = DB_PATH) -> str:
    init_db(db_path)
    with connect(db_path) as connection:
        return _save(connection, code, name)


def import_clients(path: Path, db_path: Path = DB_PATH) -> dict[str, int]:
    if not path.is_file():
        raise ValueError(f"Arquivo CSV não encontrado: {path}")
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or not {"codigo", "nome"}.issubset(reader.fieldnames):
            raise ValueError("O CSV deve conter as colunas codigo,nome.")
        rows = list(reader)
    if not rows:
        raise ValueError("O CSV não possui clientes.")

    results = {"cadastrado": 0, "atualizado": 0, "inalterado": 0}
    seen: set[str] = set()
    init_db(db_path)
    with connect(db_path) as connection:
        for line, row in enumerate(rows, start=2):
            try:
                code, name = _normalized(row.get("codigo", ""), row.get("nome", ""))
                if code in seen:
                    raise ValueError(f"Código repetido no CSV: {code}.")
                seen.add(code)
                results[_save(connection, code, name)] += 1
            except ValueError as error:
                raise ValueError(f"Linha {line}: {error}") from error
    return results
