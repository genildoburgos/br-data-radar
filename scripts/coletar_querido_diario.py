#!/usr/bin/env python3
"""Coleta publicações recentes do Querido Diário (Radar de Diários Oficiais)."""

import argparse
import json
import time
from datetime import datetime, timedelta

import requests

from config_loader import RAW_DIR, load_config


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Consulta API pública do Querido Diário com retry e filtros configuráveis."
    )
    parser.add_argument("--dias", type=int, default=None, help="Dias para trás.")
    parser.add_argument("--size", type=int, default=10, help="Resultados por termo.")
    parser.add_argument(
        "--apenas-piloto",
        action="store_true",
        help="Filtra pelos municípios definidos em municipios_piloto_ibge no config.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    config = load_config()
    qd_cfg = config["querido_diario"]

    dias = args.dias if args.dias is not None else int(qd_cfg["dias_janela_padrao"])
    hoje = datetime.now().date()
    since_date = (hoje - timedelta(days=dias)).isoformat()
    until_date = hoje.isoformat()
    coletado_em = datetime.now().astimezone().isoformat(timespec="seconds")

    url_gazettes = f"{qd_cfg['url_base'].rstrip('/')}/gazettes"
    territory_ids = (
        list(qd_cfg["municipios_piloto_ibge"].keys()) if args.apenas_piloto else []
    )
    termos = qd_cfg.get("termos_busca", [])

    resultados = []
    for idx, termo in enumerate(termos):
        if idx > 0:
            time.sleep(1.5)

        params: list[tuple[str, str | int]] = [
            ("querystring", termo),
            ("published_since", since_date),
            ("published_until", until_date),
            ("sort_by", "descending_date"),
            ("excerpt_size", int(qd_cfg.get("excerpt_size", 600))),
            ("number_of_excerpts", int(qd_cfg.get("number_of_excerpts", 2))),
            ("size", args.size),
        ]
        for tid in territory_ids:
            params.append(("territory_ids", tid))

        resp = None
        for tentativa in range(1, 3):
            try:
                resp = requests.get(url_gazettes, params=params, timeout=60)
                resp.raise_for_status()
                break
            except requests.RequestException as exc:
                print(f"[aviso] Tentativa {tentativa}/2 falhou para '{termo}': {exc}")
                time.sleep(2.0)

        if resp is None or not resp.ok:
            print(f"[aviso] Pulando '{termo}' nesta execução.")
            continue

        payload = resp.json()
        for g in payload.get("gazettes", []):
            resultados.append(
                {
                    "termo_busca": termo,
                    "territory_id": str(g.get("territory_id", "")),
                    "territory_name": g.get("territory_name", ""),
                    "state_code": g.get("state_code", ""),
                    "date": g.get("date", ""),
                    "scraped_at": g.get("scraped_at", ""),
                    "url": g.get("url", ""),
                    "txt_url": g.get("txt_url", ""),
                    "excerpts": g.get("excerpts", []),
                }
            )
        print(
            f"[ok] Querido Diário '{termo}' ({since_date}..{until_date}) -> "
            f"{len(payload.get('gazettes', []))} ocorrências"
        )

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    out_path = RAW_DIR / f"querido_diario_{until_date}.json"
    out_payload = {
        "coletado_em": coletado_em,
        "published_since": since_date,
        "published_until": until_date,
        "escopo": "municipios_piloto" if args.apenas_piloto else "nacional_cobertos",
        "total_registros_brutos": len(resultados),
        "registros": resultados,
    }
    out_path.write_text(
        json.dumps(out_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"[ok] Salvo -> {out_path.name} ({len(resultados)} registros)")


if __name__ == "__main__":
    main()
