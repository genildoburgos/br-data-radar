#!/usr/bin/env python3
"""Coleta Google Trends (série temporal + interesse por UF/cidade) para Bronze."""

import argparse
import time
from datetime import datetime
from pathlib import Path

from trendspy import Trends

from config_loader import RAW_DIR, load_config, slugify


def save_dataframe(df, path: Path, label: str) -> bool:
    if df is None or getattr(df, "empty", True):
        print(f"[aviso] Sem dados retornados para {label}.")
        return False
    df.to_csv(path, encoding="utf-8-sig")
    print(f"[ok] {label} -> {path.name} ({len(df)} linhas)")
    return True


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Coleta Google Trends em lote ou avulso.")
    parser.add_argument("--termos", nargs="+", required=False, help="1 a 5 termos.")
    parser.add_argument("--lote", action="store_true", help="Lê estudos_trends do config.")
    parser.add_argument("--geo", default="BR", help="Código geográfico (padrão: BR).")
    parser.add_argument("--timeframe", default="today 12-m", help="Janela temporal.")
    parser.add_argument("--pausa", type=float, default=6.0, help="Pausa entre chamadas (s).")
    return parser.parse_args()


def collect_batch(
    tr: Trends, termos: list[str], geo: str, timeframe: str, pausa: float, stamp: str
) -> None:
    slug = slugify("_".join(termos[:3]))
    print(f"Consultando Google Trends | geo={geo} | janela={timeframe} | termos={termos}")

    df_time = tr.interest_over_time(termos, timeframe=timeframe, geo=geo)
    save_dataframe(df_time, RAW_DIR / f"trends_temporal_{slug}_{geo}_{stamp}.csv", "Série temporal")

    time.sleep(pausa)
    resolution = "REGION" if geo == "BR" else "CITY"
    df_region = tr.interest_by_region(termos, timeframe=timeframe, geo=geo, resolution=resolution)
    save_dataframe(df_region, RAW_DIR / f"trends_regiao_{slug}_{geo}_{stamp}.csv", f"Interesse por {resolution}")


def main() -> None:
    args = parse_args()
    if not args.lote and not args.termos:
        raise SystemExit("Erro: informe --termos ou --lote.")
    if args.termos and len(args.termos) > 5:
        raise SystemExit("Erro: o Google Trends compara no máximo 5 termos por consulta.")

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d")
    tr = Trends(language="pt-BR", request_delay=args.pausa)

    try:
        if args.lote:
            config = load_config()
            for estudo in config["estudos_trends"]:
                collect_batch(
                    tr,
                    estudo["termos"],
                    estudo.get("geo", args.geo),
                    estudo.get("timeframe", args.timeframe),
                    args.pausa,
                    stamp,
                )
                time.sleep(args.pausa)
        else:
            collect_batch(tr, args.termos, args.geo, args.timeframe, args.pausa, stamp)
    except Exception as exc:
        print(f"[erro] Falha na coleta do Google Trends: {exc}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
