#!/usr/bin/env python3
"""Coleta tabela mestra oficial de UFs e população do IBGE (API Localidades + SIDRA)."""

import csv
from datetime import datetime

import requests

from config_loader import RAW_DIR

URL_UFS = "https://servicodados.ibge.gov.br/api/v1/localidades/estados"
URL_SIDRA_POP = "https://apisidra.ibge.gov.br/values/t/6579/n3/all/v/9324/p/last%201"


def fetch_json(url: str, timeout: int = 30):
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    return resp.json()


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    coletado_em = datetime.now().astimezone().isoformat(timespec="seconds")

    estados = fetch_json(URL_UFS)
    pop_rows = fetch_json(URL_SIDRA_POP)

    pop_por_uf: dict[str, tuple[int | None, str]] = {}
    for row in pop_rows[1:]:
        cod_uf = str(row.get("D1C", "")).strip()
        ano_ref = str(row.get("D3N", "")).strip()
        val_raw = str(row.get("V", "")).strip()
        pop_val = int(val_raw) if val_raw.isdigit() else None
        if cod_uf:
            pop_por_uf[cod_uf] = (pop_val, ano_ref)

    out_path = RAW_DIR / "ibge_ufs_populacao.csv"
    with out_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "codigo_ibge",
                "sigla_uf",
                "nome_uf",
                "regiao",
                "populacao",
                "ano_referencia_pop",
                "coletado_em",
            ],
        )
        writer.writeheader()
        for uf in sorted(estados, key=lambda item: item["sigla"]):
            cod = str(uf["id"])
            pop_val, ano_ref = pop_por_uf.get(cod, (None, ""))
            writer.writerow(
                {
                    "codigo_ibge": cod,
                    "sigla_uf": uf["sigla"],
                    "nome_uf": uf["nome"],
                    "regiao": uf["regiao"]["nome"],
                    "populacao": pop_val if pop_val is not None else "",
                    "ano_referencia_pop": ano_ref,
                    "coletado_em": coletado_em,
                }
            )

    print(f"[ok] IBGE UFs + População -> {out_path.name} ({len(estados)} UFs)")


if __name__ == "__main__":
    main()
