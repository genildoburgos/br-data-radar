"""Utilitários compartilhados de configuração e caminhos para o br-data-radar."""

import json
import re
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT_DIR / "02_dados_brutos"
SILVER_DIR = ROOT_DIR / "03_dados_tratados"
GOLD_DIR = ROOT_DIR / "04_gold_api"
SCHEMAS_DIR = ROOT_DIR / "schemas"


def load_config() -> dict:
    """Carrega config.json se existir; caso contrário usa config.example.json."""
    custom_cfg = ROOT_DIR / "config.json"
    example_cfg = ROOT_DIR / "config.example.json"
    target = custom_cfg if custom_cfg.exists() else example_cfg
    if not target.exists():
        raise FileNotFoundError("Nenhum config.json ou config.example.json encontrado na raiz.")
    return json.loads(target.read_text(encoding="utf-8"))


def slugify(text: str) -> str:
    """Gera identificador seguro para nomes de arquivo e indicadores."""
    return re.sub(r"[^a-zA-Z0-9]+", "_", text.lower()).strip("_")[:50] or "consulta"
