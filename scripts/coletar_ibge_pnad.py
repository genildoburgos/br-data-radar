#!/usr/bin/env python3
"""Coleta Taxa de Desocupação (%) por UF da PNAD Contínua Trimestral (IBGE SIDRA)."""

import csv
from datetime import datetime

import requests

from config_loader import RAW_DIR

URL_PNAD_DESOCUP = "https://apisidra.ibge.gov.br/values/t/4093/n3/all/v/4099/p/last%204"


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    coletado_em = datetime.now().astimezone().isoformat(timespec="seconds")

    resp = requests.get(URL_PNAD_DESOCUP, timeout=30)
    resp.raise_for_status()
    rows = resp.json()

    out_path = RAW_DIR / "ibge_pnad_desocupacao_uf.csv"
    count = 0
    with out_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "codigo_ibge",
                "nome_uf",
                "trimestre_codigo",
                "trimestre_nome",
                "taxa_desocupacao_pct",
                "coletado_em",
            ],
        )
        writer.writeheader()
        for row in rows[1:]:
            val = str(row.get("V", "")).strip()
            try:
                taxa = float(val)
            except ValueError:
                continue
            writer.writerow(
                {
                    "codigo_ibge": str(row.get("D1C", "")).strip(),
                    "nome_uf": str(row.get("D1N", "")).strip(),
                    "trimestre_codigo": str(row.get("D3C", "")).strip(),
                    "trimestre_nome": str(row.get("D3N", "")).strip(),
                    "taxa_desocupacao_pct": taxa,
                    "coletado_em": coletado_em,
                }
            )
            count += 1

    print(f"[ok] IBGE PNAD Desocupação -> {out_path.name} ({count} registros)")


if __name__ == "__main__":
    main()
