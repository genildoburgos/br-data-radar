#!/usr/bin/env python3
"""Publicador opcional da camada Gold (04_gold_api/) para AWS S3 + CDN."""

import argparse
import os
from pathlib import Path

from config_loader import GOLD_DIR, load_config

CONTENT_TYPES = {
    ".json": "application/json; charset=utf-8",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".csv": "text/csv; charset=utf-8",
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Envia arquivos da camada Gold (04_gold_api/) para um bucket AWS S3."
    )
    parser.add_argument(
        "--bucket",
        default=os.environ.get("AWS_S3_BUCKET", ""),
        help="Nome do bucket S3 (ou defina AWS_S3_BUCKET).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Apenas lista os arquivos e headers Cache-Control que seriam enviados.",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not GOLD_DIR.exists():
        raise SystemExit("Erro: diretório 04_gold_api/ não encontrado. Execute gerar_gold.py antes.")

    config = load_config()
    pub_cfg = config.get("publicacao", {})
    prefixo = pub_cfg.get("s3_prefixo", "dados/").strip("/")
    cache_json = pub_cfg.get("cache_control_json", "public, max-age=300")
    cache_charts = pub_cfg.get("cache_control_charts", "public, max-age=86400")

    files = sorted(p for p in GOLD_DIR.rglob("*") if p.is_file())
    if not files:
        print("[aviso] Nenhum arquivo encontrado em 04_gold_api/.")
        return

    if args.dry_run:
        bucket_label = args.bucket or "<AWS_S3_BUCKET>"
        for file_path in files:
            rel = file_path.relative_to(GOLD_DIR).as_posix()
            s3_key = f"{prefixo}/{rel}" if prefixo else rel
            cache = cache_charts if file_path.suffix == ".png" else cache_json
            print(f"[dry-run] {rel} -> s3://{bucket_label}/{s3_key} | Cache-Control: {cache}")
        return

    if not args.bucket:
        raise SystemExit("Erro: informe --bucket ou defina a variável AWS_S3_BUCKET.")

    try:
        import boto3
    except ImportError as exc:
        raise SystemExit(
            "Erro: boto3 não está instalado. Instale com: pip install -r requirements-extras.txt"
        ) from exc

    s3 = boto3.client("s3")
    for file_path in files:
        rel = file_path.relative_to(GOLD_DIR).as_posix()
        s3_key = f"{prefixo}/{rel}" if prefixo else rel
        cache = cache_charts if file_path.suffix == ".png" else cache_json
        ctype = CONTENT_TYPES.get(file_path.suffix.lower(), "application/octet-stream")
        s3.upload_file(
            str(file_path),
            args.bucket,
            s3_key,
            ExtraArgs={"ContentType": ctype, "CacheControl": cache},
        )
        print(f"[ok] Enviado -> s3://{args.bucket}/{s3_key}")


if __name__ == "__main__":
    main()
