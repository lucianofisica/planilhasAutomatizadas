from __future__ import annotations

import argparse
import json
from pathlib import Path

from .clients import import_clients, list_clients, save_client
from .db import connect, init_db
from .examples import copy_examples_to_input, generate_examples
from .excel import ExcelExportError, export_excel
from .paths import (
    DB_PATH,
    CONFIG_PATH,
    EXAMPLES_DIR,
    INPUT_DIR,
    ORIGINALS_DIR,
    XLSX_PATH,
    ensure_directories,
)
from .processing import correct_pending, discard_pending, list_pending, process_input
from .telegram import TelegramError, configure, load_config, run


def export_after_change() -> bool:
    try:
        path = export_excel(DB_PATH, XLSX_PATH)
    except ExcelExportError as error:
        print(f"Alteração preservada no banco. {error}")
        return False
    print(f"Planilha atualizada em: {path}")
    return True


def show_status() -> None:
    init_db(DB_PATH)
    with connect(DB_PATH) as connection:
        clients = connection.execute("SELECT COUNT(*) FROM clientes").fetchone()[0]
        launches = connection.execute("SELECT COUNT(*) FROM lancamentos").fetchone()[0]
        open_pending = connection.execute(
            "SELECT COUNT(*) FROM pendencias WHERE situacao = 'aberta'"
        ).fetchone()[0]
        discarded = connection.execute(
            "SELECT COUNT(*) FROM pendencias WHERE situacao = 'descartada'"
        ).fetchone()[0]
    print(f"Clientes: {clients}")
    print(f"Lançamentos: {launches}")
    print(f"Pendências abertas: {open_pending}")
    print(f"Pendências descartadas: {discarded}")
    if CONFIG_PATH.exists():
        try:
            config = load_config(CONFIG_PATH)
        except TelegramError:
            print("Telegram: configuração inválida")
        else:
            print("Telegram: configurado")
            print(f"Grupo: {config.chat_title or config.chat_id}")
    else:
        print("Telegram: não configurado")
    print(f"Banco: {DB_PATH}")
    print(f"Planilha: {XLSX_PATH} ({'criada' if XLSX_PATH.exists() else 'não criada'})")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="planilhas-automatizadas",
        description="Processa mensagens e comprovantes locais e exporta o banco para Excel.",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("init", help="Inicializa o banco SQLite.")
    commands.add_parser("gerar-exemplos", help="Cria dados fictícios sem sobrescrever arquivos.")
    commands.add_parser("processar", help="Processa a pasta data/entrada.")
    commands.add_parser("exportar", help="Exporta o banco para Excel.")
    commands.add_parser("pendencias", help="Lista pendências abertas.")
    commands.add_parser("clientes", help="Lista clientes cadastrados.")
    commands.add_parser("status", help="Mostra o estado da instalação sem exibir segredos.")
    commands.add_parser("demo", help="Executa geração, processamento e exportação.")
    commands.add_parser(
        "configurar-telegram", help="Vincula um bot e um grupo do Telegram."
    )
    telegram = commands.add_parser(
        "telegram", help="Recebe novos comprovantes do grupo vinculado."
    )
    telegram.add_argument(
        "--uma-vez", action="store_true", help="Consulta uma vez e encerra."
    )
    telegram.add_argument("--timeout", type=int, default=30)

    correction = commands.add_parser(
        "corrigir-pendencia", help="Corrige dados e tenta criar o lançamento novamente."
    )
    correction.add_argument("id", type=int, help="ID mostrado pelo comando pendencias.")
    correction.add_argument("--cliente")
    correction.add_argument("--pedido")
    correction.add_argument("--data")
    correction.add_argument("--valor")
    correction.add_argument("--forma")
    correction.add_argument("--transacao")
    discard = commands.add_parser(
        "descartar-pendencia", help="Descarta uma pendência sem criar lançamento."
    )
    discard.add_argument("id", type=int, help="ID mostrado pelo comando pendencias.")
    discard.add_argument("--motivo", help="Motivo registrado no histórico.")
    client = commands.add_parser(
        "salvar-cliente", help="Cadastra ou atualiza um cliente pelo código."
    )
    client.add_argument("codigo")
    client.add_argument("nome")
    client_import = commands.add_parser(
        "importar-clientes", help="Cadastra ou atualiza clientes de um CSV."
    )
    client_import.add_argument("arquivo", type=Path)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    ensure_directories()
    if args.command == "init":
        init_db(DB_PATH)
        print(f"Banco inicializado em: {DB_PATH}")
    elif args.command == "gerar-exemplos":
        created, skipped = generate_examples(EXAMPLES_DIR, DB_PATH)
        copied, preserved = copy_examples_to_input(EXAMPLES_DIR, INPUT_DIR)
        print(
            f"Exemplos criados: {created}; já existentes: {skipped}; "
            f"copiados para a entrada: {copied}; preservados na entrada: {preserved}"
        )
    elif args.command == "processar":
        print(process_input(INPUT_DIR, ORIGINALS_DIR, DB_PATH).as_text())
    elif args.command == "exportar":
        try:
            print(f"Planilha exportada em: {export_excel(DB_PATH, XLSX_PATH)}")
        except ExcelExportError as error:
            print(error)
            return 1
    elif args.command == "pendencias":
        rows = list_pending(DB_PATH)
        if not rows:
            print("Nenhuma pendência aberta.")
        for row in rows:
            data = json.loads(row["dados_json"])
            print(
                f"#{row['id']} | {row['origem']} | {row['motivo']} | "
                f"dados: {json.dumps(data, ensure_ascii=False)}"
            )
    elif args.command == "clientes":
        rows = list_clients(DB_PATH)
        if not rows:
            print("Nenhum cliente cadastrado.")
        for row in rows:
            print(f"{row['codigo']} | {row['nome']}")
    elif args.command == "status":
        show_status()
    elif args.command == "salvar-cliente":
        try:
            result = save_client(args.codigo, args.nome, DB_PATH)
        except ValueError as error:
            print(error)
            return 1
        print(f"Cliente {args.codigo.strip().upper()} {result}.")
        return 0 if export_after_change() else 1
    elif args.command == "importar-clientes":
        try:
            results = import_clients(args.arquivo, DB_PATH)
        except (OSError, ValueError) as error:
            print(error)
            return 1
        print(
            f"Clientes cadastrados: {results['cadastrado']}; "
            f"atualizados: {results['atualizado']}; "
            f"inalterados: {results['inalterado']}."
        )
        return 0 if export_after_change() else 1
    elif args.command == "corrigir-pendencia":
        corrections = {
            field: getattr(args, field)
            for field in ("cliente", "pedido", "data", "valor", "forma", "transacao")
        }
        success, message = correct_pending(args.id, corrections, DB_PATH)
        print(message)
        exported = export_after_change()
        return 0 if success and exported else 1
    elif args.command == "descartar-pendencia":
        success, message = discard_pending(args.id, args.motivo, DB_PATH)
        print(message)
        if not success:
            return 1
        return 0 if export_after_change() else 1
    elif args.command == "demo":
        init_db(DB_PATH)
        created, skipped = generate_examples(EXAMPLES_DIR, DB_PATH)
        copied, preserved = copy_examples_to_input(EXAMPLES_DIR, INPUT_DIR)
        print(
            f"Exemplos criados: {created}; já existentes: {skipped}; "
            f"copiados para a entrada: {copied}; preservados na entrada: {preserved}"
        )
        print(process_input(INPUT_DIR, ORIGINALS_DIR, DB_PATH).as_text())
        try:
            print(f"Planilha exportada em: {export_excel(DB_PATH, XLSX_PATH)}")
        except ExcelExportError as error:
            print(error)
            return 1
    elif args.command == "configurar-telegram":
        try:
            configure()
        except TelegramError as error:
            print(error)
            return 1
        except KeyboardInterrupt:
            print("Configuração cancelada.")
            return 1
    elif args.command == "telegram":
        try:
            run(load_config(), once=args.uma_vez, timeout=max(1, args.timeout))
        except TelegramError as error:
            print(error)
            return 1
        except KeyboardInterrupt:
            print("Recebimento encerrado.")
            return 0
    return 0
