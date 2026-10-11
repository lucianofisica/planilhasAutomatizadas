from __future__ import annotations

import json
import os
import sqlite3
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .db import connect, init_db
from .paths import DB_PATH, XLSX_PATH


class ExcelExportError(RuntimeError):
    pass


def safe_text(value: object) -> object:
    if isinstance(value, str) and value[:1] in {"=", "+", "-", "@"}:
        return "'" + value
    return value


def _as_date(value: str | None) -> date | None:
    return date.fromisoformat(value) if value else None


def _as_datetime(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value).replace(tzinfo=None) if value else None


def _style_sheet(worksheet, widths: list[int]) -> None:
    worksheet.sheet_view.showGridLines = False
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions
    header_fill = PatternFill("solid", fgColor="17365D")
    for cell in worksheet[1]:
        cell.fill = header_fill
        cell.font = Font(name="Arial", size=10, bold=True, color="FFFFFF")
        cell.alignment = Alignment(horizontal="center", vertical="center")
    for row in worksheet.iter_rows(min_row=2):
        for cell in row:
            cell.font = Font(name="Arial", size=10, color="222222")
            cell.alignment = Alignment(vertical="center")
    for index, width in enumerate(widths, start=1):
        worksheet.column_dimensions[get_column_letter(index)].width = width


def _append_safe(worksheet, values: list[object]) -> None:
    worksheet.append([safe_text(value) for value in values])


def _populate_workbook(connection: sqlite3.Connection) -> Workbook:
    workbook = Workbook()
    clients = workbook.active
    clients.title = "Clientes"
    launches = workbook.create_sheet("Lançamentos")
    pending = workbook.create_sheet("Pendências")

    clients.append(["Código", "Nome"])
    for row in connection.execute("SELECT codigo, nome FROM clientes ORDER BY codigo"):
        _append_safe(clients, [row["codigo"], row["nome"]])
    _style_sheet(clients, [14, 32])
    clients.sheet_properties.tabColor = "4472C4"

    launches.append(
        [
            "ID",
            "Código do cliente",
            "Nome do cliente",
            "Venda/pedido",
            "Data do pagamento",
            "Valor (R$)",
            "Forma de pagamento",
            "ID da transação",
            "Origem",
            "Processado em",
            "Situação",
        ]
    )
    launch_rows = connection.execute(
        """
        SELECT l.*, c.nome AS cliente_nome
        FROM lancamentos l
        JOIN clientes c ON c.codigo = l.cliente_codigo
        ORDER BY l.id
        """
    )
    for row in launch_rows:
        _append_safe(
            launches,
            [
                row["id"],
                row["cliente_codigo"],
                row["cliente_nome"],
                row["venda_codigo"],
                _as_date(row["data_pagamento"]),
                Decimal(row["valor_centavos"]) / 100,
                row["forma_pagamento"],
                row["transacao_id"],
                row["origem"],
                _as_datetime(row["processado_em"]),
                row["situacao"],
            ],
        )
    _style_sheet(launches, [8, 18, 24, 16, 18, 14, 20, 20, 48, 22, 48])
    launches.sheet_properties.tabColor = "70AD47"
    for cell in launches["E"][1:]:
        cell.number_format = "dd/mm/yyyy"
    for cell in launches["F"][1:]:
        cell.number_format = '"R$" #,##0.00'
    for cell in launches["J"][1:]:
        cell.number_format = "dd/mm/yyyy hh:mm"

    pending.append(
        [
            "ID",
            "Origem",
            "Cliente informado",
            "Pedido",
            "Data informada",
            "Valor informado",
            "Forma",
            "Transação",
            "Motivo",
            "Situação",
            "Criada em",
        ]
    )
    for row in connection.execute("SELECT * FROM pendencias ORDER BY id"):
        data = json.loads(row["dados_json"])
        _append_safe(
            pending,
            [
                row["id"],
                row["origem"],
                data.get("cliente"),
                data.get("pedido"),
                data.get("data"),
                data.get("valor"),
                data.get("forma"),
                data.get("transacao"),
                row["motivo"],
                row["situacao"],
                _as_datetime(row["criada_em"]),
            ],
        )
    _style_sheet(pending, [8, 48, 20, 16, 18, 18, 16, 20, 60, 14, 22])
    pending.sheet_properties.tabColor = "C65911"
    for row_number in range(2, pending.max_row + 1):
        pending.cell(row=row_number, column=9).alignment = Alignment(
            vertical="top", wrap_text=True
        )
        pending.row_dimensions[row_number].height = 45
    for cell in pending["K"][1:]:
        cell.number_format = "dd/mm/yyyy hh:mm"
    return workbook


def export_excel(db_path: Path = DB_PATH, output_path: Path = XLSX_PATH) -> Path:
    init_db(db_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = output_path.with_suffix(output_path.suffix + ".tmp")
    try:
        with connect(db_path) as connection:
            workbook = _populate_workbook(connection)
        workbook.save(temporary)
        os.replace(temporary, output_path)
    except PermissionError as error:
        temporary.unlink(missing_ok=True)
        raise ExcelExportError(
            f"Não foi possível gravar '{output_path.name}'. Feche o arquivo no Excel e tente novamente; o arquivo existente foi preservado."
        ) from error
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return output_path
