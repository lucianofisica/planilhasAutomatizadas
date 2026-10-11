from __future__ import annotations

import io
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas

from .db import connect, init_db, seed_clients
from .paths import DB_PATH, EXAMPLES_DIR


MARKER = "EXEMPLO FICTÍCIO — SEM VALIDADE"


def _write_text_once(path: Path, content: str) -> bool:
    if path.exists():
        return False
    path.write_text(content.strip() + "\n", encoding="utf-8")
    return True


def _font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for candidate in (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/segoeui.ttf"),
    ):
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default()


def _draw_marker(pdf: canvas.Canvas, y: float) -> None:
    pdf.setFillColor(HexColor("#9C0006"))
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawCentredString(A4[0] / 2, y, MARKER)


def _pdf_layout_a(path: Path, fields: dict[str, str]) -> bool:
    if path.exists():
        return False
    pdf = canvas.Canvas(str(path), pagesize=A4)
    pdf.setTitle("Comprovante fictício - layout A")
    _draw_marker(pdf, 800)
    pdf.setFillColor(HexColor("#17365D"))
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(60, 750, "Comprovante de pagamento - Layout A")
    pdf.setFillColor(HexColor("#222222"))
    pdf.setFont("Helvetica", 12)
    labels = [
        ("Cliente", "cliente"),
        ("Pedido", "pedido"),
        ("Data do pagamento", "data"),
        ("Valor", "valor"),
        ("Forma de pagamento", "forma"),
        ("ID da transação", "transacao"),
    ]
    y = 690
    for label, key in labels:
        if key in fields:
            pdf.drawString(70, y, f"{label}: {fields[key]}")
            y -= 36
    pdf.setFillColor(HexColor("#666666"))
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(60, 70, "Documento gerado apenas para testar a automação local.")
    pdf.save()
    return True


def _pdf_layout_b(path: Path, fields: dict[str, str]) -> bool:
    if path.exists():
        return False
    pdf = canvas.Canvas(str(path), pagesize=A4)
    pdf.setTitle("Comprovante fictício - layout B")
    _draw_marker(pdf, 800)
    pdf.setFillColor(HexColor("#375623"))
    pdf.rect(45, 690, 505, 70, fill=0, stroke=1)
    pdf.setFont("Helvetica-Bold", 17)
    pdf.drawString(65, 725, "Recibo eletrônico - Layout B")
    labels = [
        ("Código do cliente", "cliente"),
        ("Código da venda", "pedido"),
        ("Pago em", "data"),
        ("Total", "valor"),
        ("Meio", "forma"),
        ("ID da operação", "transacao"),
    ]
    pdf.setFillColor(HexColor("#222222"))
    pdf.setFont("Helvetica", 11)
    y = 630
    for index, (label, key) in enumerate(labels):
        if key in fields:
            x = 70 if index % 2 == 0 else 310
            pdf.drawString(x, y, f"{label}: {fields[key]}")
            if index % 2 == 1:
                y -= 65
    pdf.setFillColor(HexColor("#666666"))
    pdf.setFont("Helvetica-Oblique", 9)
    pdf.drawString(60, 70, "Documento gerado apenas para testar a automação local.")
    pdf.save()
    return True


def _image_only_pdf(path: Path) -> bool:
    if path.exists():
        return False
    image = Image.new("RGB", (1200, 1680), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((80, 100, 1120, 1500), outline="#7F6000", width=6)
    draw.text((180, 180), MARKER, fill="#9C0006", font=_font(42))
    draw.text((170, 430), "Comprovante digitalizado", fill="#333333", font=_font(58))
    draw.text((170, 560), "Conteúdo somente em imagem", fill="#555555", font=_font(38))
    draw.text((170, 660), "OCR não implementado", fill="#555555", font=_font(38))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)
    pdf = canvas.Canvas(str(path), pagesize=A4)
    pdf.drawImage(ImageReader(buffer), 0, 0, width=A4[0], height=A4[1])
    pdf.save()
    return True


def _message(fields: dict[str, str]) -> str:
    labels = {
        "cliente": "Cliente",
        "pedido": "Pedido",
        "data": "Data do pagamento",
        "valor": "Valor",
        "forma": "Forma de pagamento",
        "transacao": "ID da transação",
    }
    return "\n".join(f"{labels[key]}: {value}" for key, value in fields.items())


def generate_examples(
    input_dir: Path = EXAMPLES_DIR, db_path: Path = DB_PATH
) -> tuple[int, int]:
    input_dir.mkdir(parents=True, exist_ok=True)
    init_db(db_path)
    with connect(db_path) as connection:
        seed_clients(connection)

    examples = {
        "01": {
            "cliente": "C001",
            "pedido": "PED-1001",
            "data": "10/01/2026",
            "valor": "R$ 150,00",
            "forma": "PIX",
            "transacao": "TX-A001",
        },
        "02": {
            "cliente": "C002",
            "pedido": "PED-1002",
            "data": "11/01/2026",
            "valor": "R$ 245,90",
            "forma": "Cartão",
            "transacao": "TX-B002",
        },
        "03": {
            "cliente": "C999",
            "pedido": "PED-1003",
            "data": "12/01/2026",
            "valor": "R$ 120,00",
            "forma": "PIX",
            "transacao": "TX-U003",
        },
        "04": {
            "cliente": "C001",
            "pedido": "PED-1004",
            "data": "12/01/2026",
            "forma": "PIX",
            "transacao": "TX-M004",
        },
        "05": {
            "cliente": "C001",
            "pedido": "PED-1005",
            "data": "13/01/2026",
            "valor": "R$ 80,00",
            "forma": "PIX",
            "transacao": "TX-C005",
        },
        "06": {
            "cliente": "C003",
            "pedido": "PED-1006",
            "data": "14/01/2026",
            "valor": "R$ 300,00",
            "forma": "PIX",
            "transacao": "TX-A001",
        },
        "08": {
            "cliente": "C003",
            "pedido": "PED-1008",
            "data": "15/01/2026",
            "valor": "R$ 99,90",
            "forma": "PIX",
            "transacao": "TX-C101",
        },
        "09": {
            "cliente": "C003",
            "pedido": "PED-1009",
            "data": "15/01/2026",
            "valor": "R$ 99,90",
            "forma": "PIX",
            "transacao": "TX-C102",
        },
    }

    created = skipped = 0
    for group, fields in examples.items():
        message_fields = dict(fields)
        pdf_fields = dict(fields)
        if group == "05":
            pdf_fields["valor"] = "R$ 90,00"
        text_path = input_dir / f"{group}__mensagem.txt"
        pdf_path = input_dir / f"{group}__comprovante.pdf"
        made_text = _write_text_once(text_path, _message(message_fields))
        made_pdf = (
            _pdf_layout_b(pdf_path, pdf_fields)
            if group in {"02", "06", "09"}
            else _pdf_layout_a(pdf_path, pdf_fields)
        )
        created += int(made_text) + int(made_pdf)
        skipped += int(not made_text) + int(not made_pdf)

    image_path = input_dir / "07__comprovante_imagem.pdf"
    made_image = _image_only_pdf(image_path)
    created += int(made_image)
    skipped += int(not made_image)

    source_copy = input_dir / "01__comprovante.pdf"
    duplicate = input_dir / "10__copia_mesmo_conteudo.pdf"
    if duplicate.exists():
        skipped += 1
    else:
        shutil.copy2(source_copy, duplicate)
        created += 1

    client_csv = input_dir.parent / "clientes_exemplo.csv"
    made_csv = _write_text_once(
        client_csv,
        "codigo,nome\nC001,Ana Souza\nC002,Bruno Lima\nC003,Carla Mendes",
    )
    created += int(made_csv)
    skipped += int(not made_csv)
    return created, skipped


def copy_examples_to_input(examples_dir: Path, input_dir: Path) -> tuple[int, int]:
    input_dir.mkdir(parents=True, exist_ok=True)
    copied = skipped = 0
    for source in sorted(examples_dir.iterdir()):
        if not source.is_file() or source.suffix.lower() not in {".pdf", ".txt"}:
            continue
        destination = input_dir / source.name
        if destination.exists():
            skipped += 1
        else:
            shutil.copy2(source, destination)
            copied += 1
    return copied, skipped
