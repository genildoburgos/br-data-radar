#!/usr/bin/env python3
"""Transforma dados Bronze (Trends + IBGE + Querido Diário) em Série Histórica Silver idempotente."""

import csv
import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

import pandas as pd

from config_loader import RAW_DIR, SILVER_DIR, load_config, slugify

SILVER_FIELDS = [
    "registro_id",
    "estudo_id",
    "indicador",
    "granularidade_temporal",
    "periodo_referencia",
    "coletado_em",
    "escopo_geo",
    "codigo_ibge",
    "nome_geo",
    "uf",
    "valor",
    "unidade",
    "populacao_referencia",
    "fonte_orgao",
    "fonte_tabela",
    "fonte_url",
]


def load_ibge_ufs() -> dict[str, dict]:
    ibge_path = RAW_DIR / "ibge_ufs_populacao.csv"
    if not ibge_path.exists():
        raise FileNotFoundError("ibge_ufs_populacao.csv não encontrado. Execute coletar_ibge_base.py primeiro.")
    ufs: dict[str, dict] = {}
    with ibge_path.open("r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            ufs[row["sigla_uf"].strip()] = {
                "codigo_ibge": row["codigo_ibge"].strip(),
                "nome_uf": row["nome_uf"].strip(),
                "populacao": int(row["populacao"]) if row["populacao"] else None,
            }
    return ufs


def load_existing_silver(path: Path) -> dict[str, dict]:
    records: dict[str, dict] = {}
    if not path.exists():
        return records
    with path.open("r", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            records[row["registro_id"]] = row
    return records


def save_silver(path: Path, records: dict[str, dict]) -> None:
    SILVER_DIR.mkdir(parents=True, exist_ok=True)
    ordered = sorted(
        records.values(),
        key=lambda r: (r["estudo_id"], r["periodo_referencia"], r["escopo_geo"], r["codigo_ibge"], r["indicador"]),
    )
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=SILVER_FIELDS)
        writer.writeheader()
        writer.writerows(ordered)


def process_trends_to_silver(config: dict, ufs_ibge: dict[str, dict]) -> int:
    silver_path = SILVER_DIR / "serie_historica_trends.csv"
    records = load_existing_silver(silver_path)
    coletado_em = datetime.now().astimezone().isoformat(timespec="seconds")

    for estudo in config.get("estudos_trends", []):
        estudo_id = estudo["estudo_id"]
        termos = estudo["termos"]
        slug = slugify("_".join(termos[:3]))

        reg_files = sorted(RAW_DIR.glob(f"trends_regiao_{slug}_*.csv"))
        if reg_files:
            latest_reg = reg_files[-1]
            m = re.search(r"(\d{4}-\d{2}-\d{2})\.csv$", latest_reg.name)
            periodo_ref = m.group(1)[:7] if m else datetime.now().strftime("%Y-%m")
            df_reg = pd.read_csv(latest_reg)
            for _, row in df_reg.iterrows():
                geo_code = str(row.get("geoCode", "")).strip()
                sigla_uf = geo_code.replace("BR-", "") if geo_code.startswith("BR-") else ""
                if sigla_uf not in ufs_ibge:
                    continue
                uf_info = ufs_ibge[sigla_uf]
                for termo in termos:
                    if termo not in df_reg.columns:
                        continue
                    indicador = f"interesse_uf_{slugify(termo)}"
                    reg_id = f"{estudo_id}|{indicador}|{periodo_ref}|{uf_info['codigo_ibge']}"
                    records[reg_id] = {
                        "registro_id": reg_id,
                        "estudo_id": estudo_id,
                        "indicador": indicador,
                        "granularidade_temporal": "mensal",
                        "periodo_referencia": periodo_ref,
                        "coletado_em": coletado_em,
                        "escopo_geo": "UF",
                        "codigo_ibge": uf_info["codigo_ibge"],
                        "nome_geo": uf_info["nome_uf"],
                        "uf": sigla_uf,
                        "valor": float(row[termo]),
                        "unidade": "indice_0_100",
                        "populacao_referencia": uf_info["populacao"] or "",
                        "fonte_orgao": "Google Trends",
                        "fonte_tabela": latest_reg.name,
                        "fonte_url": "https://trends.google.com.br",
                    }

        tmp_files = sorted(RAW_DIR.glob(f"trends_temporal_{slug}_*.csv"))
        if tmp_files:
            latest_tmp = tmp_files[-1]
            df_tmp = pd.read_csv(latest_tmp)
            date_col = "date" if "date" in df_tmp.columns else df_tmp.columns[0]
            for _, row in df_tmp.iterrows():
                dt_str = str(row[date_col])[:10]
                try:
                    dt = datetime.strptime(dt_str, "%Y-%m-%d")
                    periodo_sem = f"{dt.isocalendar().year}-W{dt.isocalendar().week:02d}"
                except ValueError:
                    continue
                for termo in termos:
                    if termo not in df_tmp.columns:
                        continue
                    indicador = f"interesse_semanal_{slugify(termo)}"
                    reg_id = f"{estudo_id}|{indicador}|{periodo_sem}|0"
                    records[reg_id] = {
                        "registro_id": reg_id,
                        "estudo_id": estudo_id,
                        "indicador": indicador,
                        "granularidade_temporal": "semanal",
                        "periodo_referencia": periodo_sem,
                        "coletado_em": coletado_em,
                        "escopo_geo": "BR",
                        "codigo_ibge": "0",
                        "nome_geo": "Brasil",
                        "uf": "BR",
                        "valor": float(row[termo]),
                        "unidade": "indice_0_100",
                        "populacao_referencia": "",
                        "fonte_orgao": "Google Trends",
                        "fonte_tabela": latest_tmp.name,
                        "fonte_url": "https://trends.google.com.br",
                    }

    save_silver(silver_path, records)
    print(f"[ok] Silver Trends -> {silver_path.name} ({len(records)} registros únicos)")
    return len(records)


def process_querido_diario_to_silver() -> int:
    qd_files = sorted(RAW_DIR.glob("querido_diario_*.json"))
    out_path = SILVER_DIR / "radar_querido_diario.csv"
    existing: dict[str, dict] = {}
    if out_path.exists():
        with out_path.open("r", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                existing[row["registro_id"]] = row

    for qd_file in qd_files:
        payload = json.loads(qd_file.read_text(encoding="utf-8"))
        coletado_em = payload.get("coletado_em", "")
        for item in payload.get("registros", []):
            chave_raw = f"{item['territory_id']}|{item['date']}|{item['termo_busca']}|{item['url']}"
            reg_id = hashlib.sha1(chave_raw.encode("utf-8")).hexdigest()[:16]
            trecho = " | ".join(item.get("excerpts", []))
            trecho_limpo = re.sub(r"\s+", " ", trecho).strip()[:600]
            existing[reg_id] = {
                "registro_id": reg_id,
                "termo_busca": item["termo_busca"],
                "data_publicacao": item["date"],
                "codigo_ibge_municipio": item["territory_id"],
                "municipio": item["territory_name"],
                "uf": item["state_code"],
                "url_pdf_oficial": item["url"],
                "url_txt": item.get("txt_url", ""),
                "trecho_resumo": trecho_limpo,
                "coletado_em": coletado_em,
                "fonte_orgao": f"Diário Oficial de {item['territory_name']} ({item['state_code']}) via Querido Diário / OKBR (CC BY 4.0)",
            }

    SILVER_DIR.mkdir(parents=True, exist_ok=True)
    fields = [
        "registro_id",
        "termo_busca",
        "data_publicacao",
        "codigo_ibge_municipio",
        "municipio",
        "uf",
        "url_pdf_oficial",
        "url_txt",
        "trecho_resumo",
        "coletado_em",
        "fonte_orgao",
    ]
    ordered = sorted(
        existing.values(),
        key=lambda r: (r["data_publicacao"], r["uf"], r["municipio"]),
        reverse=True,
    )
    with out_path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(ordered)

    print(f"[ok] Silver Querido Diário -> {out_path.name} ({len(ordered)} registros únicos)")
    return len(ordered)


def main() -> None:
    config = load_config()
    ufs_ibge = load_ibge_ufs()
    process_trends_to_silver(config, ufs_ibge)
    process_querido_diario_to_silver()


if __name__ == "__main__":
    main()
