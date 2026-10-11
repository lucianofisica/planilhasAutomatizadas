from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pypdf import PdfReader


FIELD_ALIASES = {
    "cliente": "cliente",
    "codigo do cliente": "cliente",
    "pedido": "pedido",
    "codigo da venda": "pedido",
    "venda": "pedido",
    "data": "data",
    "data do pagamento": "data",
    "pago em": "data",
    "valor": "valor",
    "total": "valor",
    "forma": "forma",
    "forma de pagamento": "forma",
    "meio": "forma",
    "transacao": "transacao",
    "id da transacao": "transacao",
    "id da operacao": "transacao",
}


class ExtractionError(ValueError):
    pass


def normalize_label(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    return " ".join(
        "".join(char for char in normalized if not unicodedata.combining(char))
        .lower()
        .strip()
        .split()
    )


def parse_fields(text: str) -> dict[str, str]:
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if ":" not in line:
            continue
        label, value = line.split(":", 1)
        field = FIELD_ALIASES.get(normalize_label(label))
        if field and value.strip():
            fields[field] = value.strip()
    return fields


def extract_text_file(path: Path) -> dict[str, str]:
    return parse_fields(path.read_text(encoding="utf-8"))


def extract_pdf_file(path: Path) -> dict[str, str]:
    reader = PdfReader(path)
    text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    if len(text) < 20:
        raise ExtractionError(
            "PDF sem texto selecionável; pode ser digitalizado ou somente imagem (OCR não implementado)"
        )
    fields = parse_fields(text)
    if not fields or not ({"cliente", "valor"} & fields.keys()):
        raise ExtractionError("formato de PDF não reconhecido pela primeira versão")
    return fields


def parse_money_to_cents(raw: str) -> int:
    value = re.sub(r"[^0-9,.-]", "", raw.strip())
    if not value:
        raise ValueError("valor ausente")
    if "," in value and "." in value:
        value = value.replace(".", "").replace(",", ".")
    elif "," in value:
        value = value.replace(".", "").replace(",", ".")
    elif value.count(".") > 1:
        value = value.replace(".", "")
    try:
        amount = Decimal(value)
    except InvalidOperation as error:
        raise ValueError("valor inválido") from error
    cents = amount * 100
    if amount <= 0 or cents != cents.to_integral_value():
        raise ValueError("valor inválido")
    return int(cents)


def parse_date(raw: str) -> str:
    for date_format in ("%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw.strip(), date_format).date().isoformat()
        except ValueError:
            pass
    raise ValueError("data de pagamento inválida")


def comparable(field: str, value: str) -> str:
    if field == "valor":
        try:
            return str(parse_money_to_cents(value))
        except ValueError:
            return normalize_label(value)
    if field == "data":
        try:
            return parse_date(value)
        except ValueError:
            return normalize_label(value)
    return normalize_label(value)


def merge_extracted(parts: list[dict[str, str]]) -> tuple[dict[str, str], list[str]]:
    merged: dict[str, str] = {}
    conflicts: list[str] = []
    for fields in parts:
        for field, value in fields.items():
            if field in merged and comparable(field, merged[field]) != comparable(field, value):
                conflicts.append(f"informação conflitante no campo {field}")
                continue
            merged.setdefault(field, value)
    return merged, sorted(set(conflicts))
