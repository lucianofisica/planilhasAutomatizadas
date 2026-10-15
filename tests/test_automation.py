from __future__ import annotations

import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

from planilhas_automatizadas.clients import import_clients, list_clients, save_client
from planilhas_automatizadas.cli import main
from planilhas_automatizadas.db import connect, init_db
from planilhas_automatizadas.examples import copy_examples_to_input, generate_examples
from planilhas_automatizadas.excel import ExcelExportError, export_excel
from planilhas_automatizadas.extract import extract_pdf_file
from planilhas_automatizadas.processing import (
    correct_pending,
    discard_pending,
    list_pending,
    process_input,
)
from planilhas_automatizadas.telegram import (
    MAX_DOWNLOAD_BYTES,
    TelegramConfig,
    configure,
    handle_update,
    load_config,
    poll_once,
    save_config,
)


class AutomationTest(unittest.TestCase):
    def setUp(self) -> None:
        test_temp = Path("tmp") / "tests"
        test_temp.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(dir=test_temp)
        self.root = Path(self.temp.name)
        self.input_dir = self.root / "entrada"
        self.originals_dir = self.root / "originais"
        self.db_path = self.root / "banco" / "teste.sqlite3"
        self.xlsx_path = self.root / "saida" / "teste.xlsx"
        self.input_dir.mkdir()
        init_db(self.db_path)
        generate_examples(self.input_dir, self.db_path)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def test_extracts_both_supported_pdf_layouts(self) -> None:
        layout_a = extract_pdf_file(self.input_dir / "01__comprovante.pdf")
        layout_b = extract_pdf_file(self.input_dir / "02__comprovante.pdf")
        self.assertEqual(layout_a["transacao"], "TX-A001")
        self.assertEqual(layout_b["valor"], "R$ 245,90")

    def test_clients_can_be_saved_and_imported_without_duplicates(self) -> None:
        self.assertEqual(save_client(" c004 ", "  Diego   Alves ", self.db_path), "cadastrado")
        self.assertEqual(save_client("C004", "Diego A. Alves", self.db_path), "atualizado")
        csv_path = self.root / "clientes.csv"
        csv_path.write_text(
            "codigo,nome\nC004,Diego A. Alves\nC005,Elisa Ramos\n",
            encoding="utf-8",
        )
        first = import_clients(csv_path, self.db_path)
        second = import_clients(csv_path, self.db_path)
        clients = {row["codigo"]: row["nome"] for row in list_clients(self.db_path)}
        self.assertEqual(first, {"cadastrado": 1, "atualizado": 0, "inalterado": 1})
        self.assertEqual(second, {"cadastrado": 0, "atualizado": 0, "inalterado": 2})
        self.assertEqual(clients["C004"], "Diego A. Alves")
        self.assertEqual(clients["C005"], "Elisa Ramos")

    def test_cli_updates_excel_after_saving_client(self) -> None:
        output = StringIO()
        with patch("planilhas_automatizadas.cli.DB_PATH", self.db_path), patch(
            "planilhas_automatizadas.cli.XLSX_PATH", self.xlsx_path
        ), patch("planilhas_automatizadas.cli.ensure_directories"), redirect_stdout(output):
            result = main(["salvar-cliente", "C004", "Diego Alves"])
        workbook = load_workbook(self.xlsx_path, data_only=True)
        clients = list(workbook["Clientes"].values)
        self.assertEqual(result, 0)
        self.assertIn(("C004", "Diego Alves"), clients)
        self.assertIn("Planilha atualizada", output.getvalue())

    def test_status_reports_installation_without_exposing_token(self) -> None:
        config_path = self.root / "config.local.toml"
        save_config(TelegramConfig("token-supersecreto", 10, -20, "Grupo Teste"), config_path)
        output = StringIO()
        with patch("planilhas_automatizadas.cli.DB_PATH", self.db_path), patch(
            "planilhas_automatizadas.cli.XLSX_PATH", self.xlsx_path
        ), patch(
            "planilhas_automatizadas.cli.CONFIG_PATH", config_path
        ), patch("planilhas_automatizadas.cli.ensure_directories"), redirect_stdout(output):
            result = main(["status"])
        text = output.getvalue()
        self.assertEqual(result, 0)
        self.assertIn("Clientes: 3", text)
        self.assertIn("Telegram: configurado", text)
        self.assertIn("Grupo: Grupo Teste", text)
        self.assertNotIn("token-supersecreto", text)

    def test_cli_preserves_correction_when_excel_is_locked(self) -> None:
        process_input(self.input_dir, self.originals_dir, self.db_path)
        with connect(self.db_path) as connection:
            pending_id = connection.execute(
                "SELECT id FROM pendencias WHERE motivo LIKE '%cliente desconhecido%'"
            ).fetchone()[0]
        output = StringIO()
        with patch("planilhas_automatizadas.cli.DB_PATH", self.db_path), patch(
            "planilhas_automatizadas.cli.XLSX_PATH", self.xlsx_path
        ), patch("planilhas_automatizadas.cli.ensure_directories"), patch(
            "planilhas_automatizadas.excel.Workbook.save",
            side_effect=PermissionError("arquivo aberto"),
        ), redirect_stdout(output):
            result = main(
                ["corrigir-pendencia", str(pending_id), "--cliente", "C003"]
            )
        with connect(self.db_path) as connection:
            status = connection.execute(
                "SELECT situacao FROM pendencias WHERE id = ?", (pending_id,)
            ).fetchone()[0]
        self.assertEqual(result, 1)
        self.assertEqual(status, "resolvida")
        self.assertIn("preservada no banco", output.getvalue())

    def test_client_import_rolls_back_on_invalid_row(self) -> None:
        csv_path = self.root / "clientes-invalidos.csv"
        csv_path.write_text(
            "codigo,nome\nC010,Cliente Válido\nC011,Ana Souza\n",
            encoding="utf-8",
        )
        with self.assertRaisesRegex(ValueError, "Linha 3"):
            import_clients(csv_path, self.db_path)
        codes = {row["codigo"] for row in list_clients(self.db_path)}
        self.assertNotIn("C010", codes)

    def test_processing_records_expected_results_and_money_in_cents(self) -> None:
        summary = process_input(self.input_dir, self.originals_dir, self.db_path)
        self.assertEqual(summary.launches_created, 4)
        self.assertEqual(summary.pending_created, 5)
        self.assertGreaterEqual(summary.repeated_documents, 1)
        with connect(self.db_path) as connection:
            cents = connection.execute(
                "SELECT valor_centavos FROM lancamentos WHERE transacao_id = 'TX-B002'"
            ).fetchone()[0]
            reasons = " ".join(
                row[0]
                for row in connection.execute(
                    "SELECT motivo FROM pendencias ORDER BY id"
                )
            )
        self.assertEqual(cents, 24590)
        self.assertIn("cliente desconhecido", reasons)
        self.assertIn("valor ausente", reasons)
        self.assertIn("informação conflitante", reasons)
        self.assertIn("identificador de transação", reasons)
        self.assertIn("OCR não implementado", reasons)

    def test_second_run_does_not_duplicate_launches_or_pending_items(self) -> None:
        process_input(self.input_dir, self.originals_dir, self.db_path)
        second = process_input(self.input_dir, self.originals_dir, self.db_path)
        with connect(self.db_path) as connection:
            launches = connection.execute("SELECT COUNT(*) FROM lancamentos").fetchone()[0]
            pending = connection.execute("SELECT COUNT(*) FROM pendencias").fetchone()[0]
        self.assertEqual(second.launches_created, 0)
        self.assertEqual((launches, pending), (4, 5))

    def test_identical_file_with_another_name_is_recognized(self) -> None:
        process_input(self.input_dir, self.originals_dir, self.db_path)
        with connect(self.db_path) as connection:
            count = connection.execute(
                """
                SELECT COUNT(*) FROM historico_processamento
                WHERE evento = 'conteúdo repetido' AND detalhes = '10__copia_mesmo_conteudo.pdf'
                """
            ).fetchone()[0]
        self.assertEqual(count, 1)

    def test_equal_client_date_and_value_with_distinct_transactions_are_kept(self) -> None:
        process_input(self.input_dir, self.originals_dir, self.db_path)
        with connect(self.db_path) as connection:
            count = connection.execute(
                """
                SELECT COUNT(*) FROM lancamentos
                WHERE cliente_codigo = 'C003'
                  AND data_pagamento = '2026-01-15'
                  AND valor_centavos = 9990
                """
            ).fetchone()[0]
        self.assertEqual(count, 2)

    def test_pending_can_be_corrected_and_reprocessed(self) -> None:
        process_input(self.input_dir, self.originals_dir, self.db_path)
        with connect(self.db_path) as connection:
            pending_id = connection.execute(
                "SELECT id FROM pendencias WHERE motivo LIKE '%cliente desconhecido%'"
            ).fetchone()[0]
        success, message = correct_pending(
            pending_id, {"cliente": "C003"}, self.db_path
        )
        self.assertTrue(success, message)
        with connect(self.db_path) as connection:
            status = connection.execute(
                "SELECT situacao FROM pendencias WHERE id = ?", (pending_id,)
            ).fetchone()[0]
            launches = connection.execute("SELECT COUNT(*) FROM lancamentos").fetchone()[0]
        self.assertEqual(status, "resolvida")
        self.assertEqual(launches, 5)

    def test_pending_can_be_discarded_without_deleting_original(self) -> None:
        process_input(self.input_dir, self.originals_dir, self.db_path)
        with connect(self.db_path) as connection:
            row = connection.execute(
                """
                SELECT p.id, p.documento_id, d.caminho_original
                FROM pendencias p
                JOIN documentos d ON d.id = p.documento_id
                WHERE p.motivo LIKE '%cliente desconhecido%'
                """
            ).fetchone()
            launches_before = connection.execute(
                "SELECT COUNT(*) FROM lancamentos"
            ).fetchone()[0]

        success, message = discard_pending(
            row["id"], "documento fora do fluxo", self.db_path
        )
        repeated, _ = discard_pending(row["id"], None, self.db_path)

        with connect(self.db_path) as connection:
            pending_status = connection.execute(
                "SELECT situacao FROM pendencias WHERE id = ?", (row["id"],)
            ).fetchone()[0]
            document_status = connection.execute(
                "SELECT status FROM documentos WHERE id = ?", (row["documento_id"],)
            ).fetchone()[0]
            history = connection.execute(
                """
                SELECT detalhes FROM historico_processamento
                WHERE documento_id = ? AND evento = 'pendência descartada'
                """,
                (row["documento_id"],),
            ).fetchone()[0]
            launches_after = connection.execute(
                "SELECT COUNT(*) FROM lancamentos"
            ).fetchone()[0]

        self.assertTrue(success, message)
        self.assertFalse(repeated)
        self.assertEqual(pending_status, "descartada")
        self.assertEqual(document_status, "pendência descartada")
        self.assertEqual(history, "documento fora do fluxo")
        self.assertEqual(launches_after, launches_before)
        self.assertTrue(Path(row["caminho_original"]).exists())
        self.assertNotIn(row["id"], [item["id"] for item in list_pending(self.db_path)])

    def test_export_failure_preserves_existing_file(self) -> None:
        self.xlsx_path.parent.mkdir()
        self.xlsx_path.write_bytes(b"arquivo anterior")
        with patch(
            "planilhas_automatizadas.excel.Workbook.save",
            side_effect=PermissionError("arquivo aberto"),
        ):
            with self.assertRaisesRegex(ExcelExportError, "Feche o arquivo"):
                export_excel(self.db_path, self.xlsx_path)
        self.assertEqual(self.xlsx_path.read_bytes(), b"arquivo anterior")

    def test_excel_matches_database(self) -> None:
        process_input(self.input_dir, self.originals_dir, self.db_path)
        export_excel(self.db_path, self.xlsx_path)
        workbook = load_workbook(self.xlsx_path, data_only=False)
        self.assertEqual(workbook.sheetnames, ["Clientes", "Lançamentos", "Pendências"])
        with connect(self.db_path) as connection:
            counts = {
                "Clientes": connection.execute("SELECT COUNT(*) FROM clientes").fetchone()[0],
                "Lançamentos": connection.execute("SELECT COUNT(*) FROM lancamentos").fetchone()[0],
                "Pendências": connection.execute("SELECT COUNT(*) FROM pendencias").fetchone()[0],
            }
        for sheet, count in counts.items():
            self.assertEqual(workbook[sheet].max_row - 1, count)
        self.assertEqual(workbook["Lançamentos"]["F2"].data_type, "n")

    def test_examples_are_copied_without_overwriting_runtime_input(self) -> None:
        destination = self.root / "entrada-real"
        copied, skipped = copy_examples_to_input(self.input_dir, destination)
        self.assertEqual((copied, skipped), (18, 0))
        protected = destination / "01__mensagem.txt"
        protected.write_text("não sobrescrever", encoding="utf-8")
        copied, skipped = copy_examples_to_input(self.input_dir, destination)
        self.assertEqual((copied, skipped), (0, 18))
        self.assertEqual(protected.read_text(encoding="utf-8"), "não sobrescrever")

    def test_telegram_pdf_reuses_existing_processing_and_is_idempotent(self) -> None:
        telegram_input = self.root / "telegram-entrada"
        telegram_originals = self.root / "telegram-originais"
        telegram_xlsx = self.root / "telegram-saida.xlsx"
        sent_messages: list[str] = []
        telegram_input.mkdir()
        (telegram_input / "manual__mensagem.txt").write_text(
            "Cliente: DESCONHECIDO\n", encoding="utf-8"
        )

        def fake_api(_token, method, params=None, **_kwargs):
            if method == "getFile":
                return {"file_path": "documents/comprovante.pdf"}
            if method == "sendMessage":
                sent_messages.append(params["text"])
                return {"message_id": 1}
            raise AssertionError(method)

        def fake_download(_token, _file_path, destination):
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(
                (self.input_dir / "01__comprovante.pdf").read_bytes()
            )

        config = TelegramConfig("segredo", 999, -100123, "Comprovantes")
        update = {
            "update_id": 500,
            "message": {
                "message_id": 42,
                "chat": {"id": -100123, "type": "supergroup"},
                "caption": (
                    "Cliente: C001\nPedido: PED-1001\nData do pagamento: 10/01/2026\n"
                    "Valor: R$ 150,00\nForma de pagamento: PIX\nID da transação: TX-A001"
                ),
                "document": {
                    "file_id": "arquivo-1",
                    "file_unique_id": "unico-1",
                    "file_name": "comprovante.pdf",
                    "mime_type": "application/pdf",
                    "file_size": 2048,
                },
            },
        }
        result = handle_update(
            config,
            update,
            telegram_input,
            telegram_originals,
            self.db_path,
            telegram_xlsx,
            fake_api,
            fake_download,
        )
        repeated = handle_update(
            config,
            update,
            telegram_input,
            telegram_originals,
            self.db_path,
            telegram_xlsx,
            fake_api,
            fake_download,
        )
        with connect(self.db_path) as connection:
            launches = connection.execute("SELECT COUNT(*) FROM lancamentos").fetchone()[0]
            pending = connection.execute("SELECT COUNT(*) FROM pendencias").fetchone()[0]
            original_name = connection.execute(
                "SELECT nome_original FROM documentos WHERE tipo = 'pdf'"
            ).fetchone()[0]
            status = connection.execute(
                "SELECT status FROM telegram_updates WHERE bot_id = 999 AND update_id = 500"
            ).fetchone()[0]
        self.assertEqual(
            (result, repeated, launches, pending, original_name, status),
            ("lançamento", "já processado", 1, 0, "comprovante.pdf", "lançamento"),
        )
        self.assertEqual(
            sent_messages[0],
            "comprovante.pdf: registrado e aguardando conferência.",
        )

    def test_telegram_pending_response_has_original_name_and_reason(self) -> None:
        telegram_input = self.root / "telegram-pending-entrada"
        telegram_originals = self.root / "telegram-pending-originais"
        sent_messages: list[str] = []

        def fake_api(_token, method, params=None, **_kwargs):
            if method == "getFile":
                return {"file_path": "documents/pendente.pdf"}
            if method == "sendMessage":
                sent_messages.append(params["text"])
                return {"message_id": 1}
            raise AssertionError(method)

        def fake_download(_token, _file_path, destination):
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(
                (self.input_dir / "03__comprovante.pdf").read_bytes()
            )

        update = {
            "update_id": 501,
            "message": {
                "message_id": 43,
                "chat": {"id": -100123, "type": "supergroup"},
                "document": {
                    "file_id": "arquivo-2",
                    "file_unique_id": "unico-2",
                    "file_name": "cliente 03.pdf",
                    "mime_type": "application/pdf",
                    "file_size": 2048,
                },
            },
        }
        result = handle_update(
            TelegramConfig("segredo", 999, -100123, "Comprovantes"),
            update,
            telegram_input,
            telegram_originals,
            self.db_path,
            self.root / "telegram-pending.xlsx",
            fake_api,
            fake_download,
        )
        self.assertEqual(result, "pendência")
        self.assertEqual(
            sent_messages[0],
            "cliente 03.pdf: pendência — cliente desconhecido ou ambíguo.",
        )

    def test_telegram_rejects_non_pdf_and_oversized_file(self) -> None:
        sent_messages: list[str] = []

        def fake_api(_token, method, params=None, **_kwargs):
            if method == "sendMessage":
                sent_messages.append(params["text"])
                return {"message_id": 1}
            raise AssertionError(method)

        config = TelegramConfig("segredo", 999, -100123, "Comprovantes")
        base_message = {
            "message_id": 50,
            "chat": {"id": -100123, "type": "supergroup"},
        }
        non_pdf = {
            "update_id": 600,
            "message": {
                **base_message,
                "document": {
                    "file_id": "texto",
                    "file_unique_id": "texto-unico",
                    "file_name": "anotacoes.txt",
                    "mime_type": "text/plain",
                    "file_size": 10,
                },
            },
        }
        oversized = {
            "update_id": 601,
            "message": {
                **base_message,
                "message_id": 51,
                "document": {
                    "file_id": "grande",
                    "file_unique_id": "grande-unico",
                    "file_name": "grande.pdf",
                    "mime_type": "application/pdf",
                    "file_size": MAX_DOWNLOAD_BYTES + 1,
                },
            },
        }
        first = handle_update(
            config,
            non_pdf,
            db_path=self.db_path,
            api_call_fn=fake_api,
        )
        second = handle_update(
            config,
            oversized,
            db_path=self.db_path,
            api_call_fn=fake_api,
        )
        self.assertEqual((first, second), ("ignorado", "ignorado"))
        self.assertEqual(
            sent_messages,
            [
                "anotacoes.txt: envie como documento PDF.",
                "grande.pdf: PDF maior que 20 MB.",
            ],
        )

    def test_poll_continues_after_unexpected_update_failure(self) -> None:
        updates = [{"update_id": 700}, {"update_id": 701}]
        handled: list[int] = []
        notifications: list[str] = []

        def fake_api(_token, method, params=None, **_kwargs):
            if method == "getUpdates":
                return updates
            if method == "sendMessage":
                notifications.append(params["text"])
                return {"message_id": 1}
            raise AssertionError(method)

        def fake_handle(_config, update, **_kwargs):
            handled.append(update["update_id"])
            if update["update_id"] == 700:
                raise ValueError("conteúdo inválido")
            return "ignorado"

        config = TelegramConfig("segredo", 999, -100123, "Comprovantes")
        with patch("planilhas_automatizadas.telegram.api_call", side_effect=fake_api), patch(
            "planilhas_automatizadas.telegram.handle_update", side_effect=fake_handle
        ):
            count = poll_once(config, timeout=1, db_path=self.db_path)
        with connect(self.db_path) as connection:
            status = connection.execute(
                "SELECT status FROM telegram_updates WHERE update_id = 700"
            ).fetchone()[0]
        self.assertEqual(count, 2)
        self.assertEqual(handled, [700, 701])
        self.assertEqual(status, "erro")
        self.assertEqual(notifications, [])

    def test_telegram_configuration_round_trip(self) -> None:
        path = self.root / "config.local.toml"
        expected = TelegramConfig("token-secreto", 10, -20, "Grupo privado")
        save_config(expected, path)
        self.assertEqual(load_config(path), expected)

    def test_telegram_configuration_requires_group_administrator(self) -> None:
        path = self.root / "config.local.toml"

        def fake_api(_token, method, _params=None, **_kwargs):
            responses = {
                "getMe": {"id": 77, "username": "planilhas_bot"},
                "getUpdates": [
                    {
                        "update_id": 1,
                        "message": {
                            "text": "/vincular",
                            "chat": {
                                "id": -88,
                                "type": "supergroup",
                                "title": "Comprovantes",
                            },
                            "from": {"id": 99},
                        },
                    }
                ],
                "getChatMember": {"status": "administrator"},
                "sendMessage": {"message_id": 2},
            }
            return responses[method]

        with patch(
            "planilhas_automatizadas.telegram.getpass.getpass",
            return_value="token",
        ), patch("planilhas_automatizadas.telegram.api_call", side_effect=fake_api):
            configured = configure(path)
        self.assertEqual(configured, TelegramConfig("token", 77, -88, "Comprovantes"))
        self.assertEqual(load_config(path), configured)


if __name__ == "__main__":
    unittest.main()
