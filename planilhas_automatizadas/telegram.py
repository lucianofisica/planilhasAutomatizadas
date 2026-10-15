from __future__ import annotations

import getpass
import json
import os
import re
import shutil
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .db import connect, init_db
from .excel import ExcelExportError, export_excel
from .paths import CONFIG_PATH, DB_PATH, INPUT_DIR, ORIGINALS_DIR, XLSX_PATH
from .processing import now_iso, process_input


MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024
INVALID_FILENAME_CHARS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


class TelegramError(RuntimeError):
    pass


@dataclass(frozen=True)
class TelegramConfig:
    bot_token: str
    bot_id: int
    chat_id: int
    chat_title: str = ""


def safe_filename(value: str, fallback: str = "arquivo") -> str:
    name = INVALID_FILENAME_CHARS.sub("_", Path(value).name).strip(" .")
    return name[:180] or fallback


def safe_pdf_name(value: str) -> str:
    stem = Path(safe_filename(value, "comprovante")).stem[:160].strip(" .")
    return f"{stem}.pdf"


def save_config(config: TelegramConfig, path: Path = CONFIG_PATH) -> None:
    path.write_text(
        "[telegram]\n"
        f"bot_token = {json.dumps(config.bot_token)}\n"
        f"bot_id = {config.bot_id}\n"
        f"chat_id = {config.chat_id}\n"
        f"chat_title = {json.dumps(config.chat_title, ensure_ascii=False)}\n",
        encoding="utf-8",
    )
    try:
        path.chmod(0o600)
    except OSError:
        pass


def load_config(path: Path = CONFIG_PATH) -> TelegramConfig:
    if not path.exists():
        raise TelegramError(
            "Configuração do Telegram não encontrada. Execute 'configurar-telegram'."
        )
    data = tomllib.loads(path.read_text(encoding="utf-8")).get("telegram", {})
    token = os.environ.get("TELEGRAM_BOT_TOKEN") or data.get("bot_token", "")
    try:
        bot_id = int(data["bot_id"])
        chat_id = int(data["chat_id"])
    except (KeyError, TypeError, ValueError) as error:
        raise TelegramError("Configuração do Telegram incompleta.") from error
    if not token or not bot_id or not chat_id:
        raise TelegramError("Configuração do Telegram incompleta.")
    return TelegramConfig(token, bot_id, chat_id, str(data.get("chat_title", "")))


def api_call(
    token: str,
    method: str,
    params: dict[str, object] | None = None,
    timeout: int = 40,
) -> object:
    encoded: dict[str, object] = {}
    for key, value in (params or {}).items():
        encoded[key] = json.dumps(value) if isinstance(value, (list, dict)) else value
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=urllib.parse.urlencode(encoded).encode("utf-8"),
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
    except urllib.error.HTTPError as error:
        try:
            description = json.loads(error.read()).get("description", "requisição recusada")
        except (ValueError, AttributeError):
            description = "requisição recusada"
        raise TelegramError(
            f"Telegram recusou {method} (HTTP {error.code}): {description}"
        ) from error
    except OSError as error:
        raise TelegramError(f"Falha de conexão com o Telegram em {method}.") from error
    if not payload.get("ok"):
        raise TelegramError(
            f"Telegram recusou {method}: {payload.get('description', 'erro desconhecido')}"
        )
    return payload["result"]


def download_file(
    token: str, file_path: str, destination: Path, timeout: int = 60
) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(destination.suffix + ".part")
    try:
        with urllib.request.urlopen(
            f"https://api.telegram.org/file/bot{token}/{file_path}", timeout=timeout
        ) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
        os.replace(temporary, destination)
    except OSError as error:
        temporary.unlink(missing_ok=True)
        raise TelegramError("Não foi possível baixar o documento do Telegram.") from error


def _record_update(
    config: TelegramConfig,
    update_id: int,
    chat_id: int | None,
    message_id: int | None,
    file_unique_id: str | None,
    status: str,
    details: str,
    db_path: Path,
) -> None:
    with connect(db_path) as connection:
        connection.execute(
            """
            INSERT OR REPLACE INTO telegram_updates
                (bot_id, update_id, chat_id, message_id, file_unique_id,
                 status, detalhes, processado_em)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                config.bot_id,
                update_id,
                chat_id,
                message_id,
                file_unique_id,
                status,
                details,
                now_iso(),
            ),
        )


def _already_processed(config: TelegramConfig, update_id: int, db_path: Path) -> bool:
    with connect(db_path) as connection:
        return (
            connection.execute(
                "SELECT 1 FROM telegram_updates WHERE bot_id = ? AND update_id = ?",
                (config.bot_id, update_id),
            ).fetchone()
            is not None
        )


def _file_seen(config: TelegramConfig, file_unique_id: str, db_path: Path) -> bool:
    with connect(db_path) as connection:
        return (
            connection.execute(
                """
                SELECT 1 FROM telegram_updates
                WHERE bot_id = ? AND file_unique_id = ?
                  AND status IN ('lançamento', 'pendência', 'repetido')
                LIMIT 1
                """,
                (config.bot_id, file_unique_id),
            ).fetchone()
            is not None
        )


def _last_update_id(config: TelegramConfig, db_path: Path) -> int | None:
    with connect(db_path) as connection:
        row = connection.execute(
            "SELECT MAX(update_id) FROM telegram_updates WHERE bot_id = ?",
            (config.bot_id,),
        ).fetchone()
    return int(row[0]) if row and row[0] is not None else None


def _pending_reason(group: str, filename: str, db_path: Path) -> str:
    with connect(db_path) as connection:
        row = connection.execute(
            """
            SELECT motivo FROM pendencias
            WHERE grupo = ? AND situacao = 'aberta'
            ORDER BY id DESC LIMIT 1
            """,
            (group,),
        ).fetchone()
    reason = row["motivo"].split(";", 1)[0].strip() if row else "revisão necessária"
    if reason.startswith(f"{filename}:"):
        reason = reason.split(":", 1)[1].strip()
    return reason.rstrip(".")


def handle_update(
    config: TelegramConfig,
    update: dict[str, object],
    input_dir: Path = INPUT_DIR,
    originals_dir: Path = ORIGINALS_DIR,
    db_path: Path = DB_PATH,
    xlsx_path: Path = XLSX_PATH,
    api_call_fn: Callable[..., object] = api_call,
    download_fn: Callable[[str, str, Path], None] = download_file,
) -> str:
    init_db(db_path)
    update_id = int(update["update_id"])
    if _already_processed(config, update_id, db_path):
        return "já processado"

    message = update.get("message")
    if not isinstance(message, dict):
        _record_update(config, update_id, None, None, None, "ignorado", "sem mensagem", db_path)
        return "ignorado"
    chat = message.get("chat") if isinstance(message.get("chat"), dict) else {}
    chat_id = int(chat.get("id", 0))
    message_id = int(message.get("message_id", 0))
    if chat_id != config.chat_id:
        _record_update(
            config, update_id, chat_id, message_id, None, "ignorado", "outro grupo", db_path
        )
        return "ignorado"

    document = message.get("document")
    if not isinstance(document, dict):
        _record_update(
            config, update_id, chat_id, message_id, None, "ignorado", "sem PDF", db_path
        )
        return "ignorado"
    raw_filename = str(document.get("file_name", ""))
    display_filename = safe_filename(raw_filename)
    mime_type = str(document.get("mime_type", ""))
    file_unique_id = str(document.get("file_unique_id", "")) or None
    if not raw_filename.lower().endswith(".pdf") and mime_type != "application/pdf":
        _record_update(
            config,
            update_id,
            chat_id,
            message_id,
            file_unique_id,
            "ignorado",
            "arquivo não é PDF",
            db_path,
        )
        api_call_fn(
            config.bot_token,
            "sendMessage",
            {
                "chat_id": chat_id,
                "text": f"{display_filename}: envie como documento PDF.",
            },
        )
        return "ignorado"
    filename = safe_pdf_name(raw_filename)
    if int(document.get("file_size", 0)) > MAX_DOWNLOAD_BYTES:
        _record_update(
            config,
            update_id,
            chat_id,
            message_id,
            file_unique_id,
            "ignorado",
            "PDF maior que 20 MB",
            db_path,
        )
        api_call_fn(
            config.bot_token,
            "sendMessage",
            {"chat_id": chat_id, "text": f"{filename}: PDF maior que 20 MB."},
        )
        return "ignorado"
    if file_unique_id and _file_seen(config, file_unique_id, db_path):
        _record_update(
            config,
            update_id,
            chat_id,
            message_id,
            file_unique_id,
            "repetido",
            "arquivo já recebido",
            db_path,
        )
        api_call_fn(
            config.bot_token,
            "sendMessage",
            {"chat_id": chat_id, "text": f"{filename}: comprovante já recebido."},
        )
        return "repetido"

    group = f"tg-{str(chat_id).replace('-', 'n')}-{message_id}"
    pdf_path = input_dir / f"{group}__{filename}"
    caption_path = input_dir / f"{group}__mensagem.txt"
    file_info = api_call_fn(
        config.bot_token, "getFile", {"file_id": document["file_id"]}
    )
    download_fn(config.bot_token, str(file_info["file_path"]), pdf_path)
    caption = str(message.get("caption", "")).strip()
    if caption:
        caption_path.write_text(caption + "\n", encoding="utf-8")

    summary = process_input(input_dir, originals_dir, db_path, only_group=group)
    export_warning = ""
    try:
        export_excel(db_path, xlsx_path)
    except ExcelExportError as error:
        export_warning = f" {error}"
    if summary.launches_created:
        status = "lançamento"
        response = f"{filename}: registrado e aguardando conferência."
    elif summary.pending_created:
        status = "pendência"
        response = f"{filename}: pendência — {_pending_reason(group, filename, db_path)}."
    else:
        status = "repetido"
        response = f"{filename}: comprovante já processado."
    _record_update(
        config,
        update_id,
        chat_id,
        message_id,
        file_unique_id,
        status,
        response,
        db_path,
    )
    api_call_fn(
        config.bot_token,
        "sendMessage",
        {"chat_id": chat_id, "text": response + export_warning},
    )
    return status


def poll_once(
    config: TelegramConfig,
    timeout: int = 30,
    **handle_options: object,
) -> int:
    init_db(Path(handle_options.get("db_path", DB_PATH)))
    last_id = _last_update_id(config, Path(handle_options.get("db_path", DB_PATH)))
    params: dict[str, object] = {
        "timeout": timeout,
        "allowed_updates": ["message"],
    }
    if last_id is not None:
        params["offset"] = last_id + 1
    updates = api_call(
        config.bot_token, "getUpdates", params, timeout=max(40, timeout + 10)
    )
    for update in updates:
        try:
            handle_update(config, update, **handle_options)
        except TelegramError:
            raise
        except Exception as error:
            message = update.get("message") if isinstance(update, dict) else None
            message = message if isinstance(message, dict) else {}
            chat = message.get("chat") if isinstance(message.get("chat"), dict) else {}
            document = (
                message.get("document")
                if isinstance(message.get("document"), dict)
                else {}
            )
            update_id = int(update["update_id"])
            chat_id = int(chat.get("id", 0)) or None
            message_id = int(message.get("message_id", 0)) or None
            file_unique_id = str(document.get("file_unique_id", "")) or None
            _record_update(
                config,
                update_id,
                chat_id,
                message_id,
                file_unique_id,
                "erro",
                f"falha inesperada ({type(error).__name__})",
                Path(handle_options.get("db_path", DB_PATH)),
            )
            print(f"Atualização {update_id} falhou ({type(error).__name__}); lote continuará.")
            if chat_id == config.chat_id:
                notifier = handle_options.get("api_call_fn", api_call)
                try:
                    notifier(
                        config.bot_token,
                        "sendMessage",
                        {
                            "chat_id": chat_id,
                            "text": (
                                f"{safe_filename(str(document.get('file_name', '')))}: "
                                "falha inesperada; reenvie o arquivo."
                            ),
                        },
                    )
                except Exception:
                    pass
    return len(updates)


def run(config: TelegramConfig, once: bool = False, timeout: int = 30) -> None:
    print(
        f"Ouvindo o grupo '{config.chat_title or config.chat_id}'. "
        "Pressione Ctrl+C para encerrar."
    )
    while True:
        try:
            poll_once(config, timeout=timeout)
            if once:
                return
        except TelegramError as error:
            if once:
                raise
            print(f"{error} Nova tentativa em 5 segundos.")
            time.sleep(5)


def configure(path: Path = CONFIG_PATH) -> TelegramConfig:
    token = getpass.getpass("Cole o token fornecido pelo @BotFather: ").strip()
    if not token:
        raise TelegramError("Token não informado.")
    me = api_call(token, "getMe")
    print(
        "No @BotFather, use /setprivacy e escolha Disable. Depois remova e adicione "
        "novamente o bot ao grupo privado de comprovantes. Envie /vincular no grupo."
    )
    offset: int | None = None
    while True:
        params: dict[str, object] = {"timeout": 30, "allowed_updates": ["message"]}
        if offset is not None:
            params["offset"] = offset
        updates = api_call(token, "getUpdates", params, timeout=40)
        for update in updates:
            offset = int(update["update_id"]) + 1
            message = update.get("message", {})
            text = str(message.get("text", "")).split("@", 1)[0]
            chat = message.get("chat", {})
            sender = message.get("from", {})
            if text != "/vincular" or chat.get("type") not in {"group", "supergroup"}:
                continue
            member = api_call(
                token,
                "getChatMember",
                {"chat_id": chat["id"], "user_id": sender["id"]},
            )
            if member.get("status") not in {"creator", "administrator"}:
                api_call(
                    token,
                    "sendMessage",
                    {"chat_id": chat["id"], "text": "Somente um administrador pode vincular o grupo."},
                )
                continue
            config = TelegramConfig(
                token,
                int(me["id"]),
                int(chat["id"]),
                str(chat.get("title", "")),
            )
            save_config(config, path)
            api_call(
                token,
                "sendMessage",
                {
                    "chat_id": chat["id"],
                    "text": "Grupo vinculado. Envie um PDF; a legenda é opcional.",
                },
            )
            print(f"Grupo vinculado: {config.chat_title or config.chat_id}")
            return config
