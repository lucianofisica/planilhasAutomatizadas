from pathlib import Path


ROOT = Path(__file__).resolve().parent.parent
EXAMPLES_DIR = ROOT / "examples" / "entrada"
DATA_DIR = ROOT / "data"
INPUT_DIR = DATA_DIR / "entrada"
ORIGINALS_DIR = DATA_DIR / "originais"
DB_PATH = DATA_DIR / "banco" / "automacao.sqlite3"
OUTPUT_DIR = DATA_DIR / "saida"
XLSX_PATH = OUTPUT_DIR / "planilhas_automatizadas.xlsx"
CONFIG_PATH = ROOT / "config.local.toml"


def ensure_directories() -> None:
    for path in (EXAMPLES_DIR, INPUT_DIR, ORIGINALS_DIR, DB_PATH.parent, OUTPUT_DIR):
        path.mkdir(parents=True, exist_ok=True)
