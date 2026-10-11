from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from .paths import DB_PATH


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS clientes (
    codigo TEXT PRIMARY KEY,
    nome TEXT NOT NULL COLLATE NOCASE UNIQUE
);

CREATE TABLE IF NOT EXISTS documentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    nome_original TEXT NOT NULL,
    caminho_original TEXT NOT NULL,
    hash_sha256 TEXT NOT NULL UNIQUE,
    tipo TEXT NOT NULL CHECK (tipo IN ('texto', 'pdf')),
    grupo TEXT NOT NULL,
    recebido_em TEXT NOT NULL,
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS historico_processamento (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    documento_id INTEGER NOT NULL REFERENCES documentos(id),
    evento TEXT NOT NULL,
    detalhes TEXT NOT NULL,
    criado_em TEXT NOT NULL,
    UNIQUE (documento_id, evento, detalhes)
);

CREATE TABLE IF NOT EXISTS lancamentos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    cliente_codigo TEXT NOT NULL REFERENCES clientes(codigo),
    venda_codigo TEXT,
    data_pagamento TEXT NOT NULL,
    valor_centavos INTEGER NOT NULL CHECK (valor_centavos > 0),
    forma_pagamento TEXT NOT NULL,
    transacao_id TEXT,
    documento_id INTEGER NOT NULL REFERENCES documentos(id),
    origem TEXT NOT NULL,
    processado_em TEXT NOT NULL,
    situacao TEXT NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_lancamentos_transacao
ON lancamentos(transacao_id) WHERE transacao_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS pendencias (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    chave_unica TEXT NOT NULL UNIQUE,
    documento_id INTEGER NOT NULL REFERENCES documentos(id),
    origem TEXT NOT NULL,
    grupo TEXT NOT NULL,
    dados_json TEXT NOT NULL,
    motivo TEXT NOT NULL,
    situacao TEXT NOT NULL DEFAULT 'aberta',
    criada_em TEXT NOT NULL,
    atualizada_em TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS telegram_updates (
    bot_id INTEGER NOT NULL,
    update_id INTEGER NOT NULL,
    chat_id INTEGER,
    message_id INTEGER,
    file_unique_id TEXT,
    status TEXT NOT NULL,
    detalhes TEXT NOT NULL,
    processado_em TEXT NOT NULL,
    PRIMARY KEY (bot_id, update_id)
);

CREATE INDEX IF NOT EXISTS ix_telegram_arquivo
ON telegram_updates(bot_id, file_unique_id)
WHERE file_unique_id IS NOT NULL;
"""


@contextmanager
def connect(db_path: Path = DB_PATH) -> Iterator[sqlite3.Connection]:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db(db_path: Path = DB_PATH) -> None:
    with connect(db_path) as connection:
        connection.executescript(SCHEMA)


def seed_clients(connection: sqlite3.Connection) -> None:
    connection.executemany(
        "INSERT OR IGNORE INTO clientes(codigo, nome) VALUES (?, ?)",
        [
            ("C001", "Ana Souza"),
            ("C002", "Bruno Lima"),
            ("C003", "Carla Mendes"),
        ],
    )
