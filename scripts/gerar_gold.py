#!/usr/bin/env python3
"""Gera camada Gold (JSONs validados contra Schema, gatilhos, manifesto e gráficos PNG)."""

import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

import jsonschema
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from config_loader import GOLD_DIR, SCHEMAS_DIR, SILVER_DIR, load_config, slugify


def validate_json(data: dict, schema_filename: str) -> None:
    schema = json.loads((SCHEMAS_DIR / schema_filename).read_text(encoding="utf-8"))
    jsonschema.validate(instance=data, schema=schema)


def render_ranking_chart(
    df_uf: pd.DataFrame, titulo: str, periodo_ref: str, marca_rodape: str, out_path: Path
) -> None:
    top10 = df_uf.sort_values("valor", ascending=False).head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=140)
    bars = ax.barh(
        top10["nome_geo"] + " (" + top10["uf"] + ")",
        top10["valor"],
        color="#1d4ed8",
        height=0.65,
    )
    for bar in bars:
        width = bar.get_width()
        ax.text(
            width + 1,
            bar.get_y() + bar.get_height() / 2,
            f"{width:.0f}",
            va="center",
            fontsize=9,
            color="#1e293b",
        )
    ax.set_xlim(0, max(105, float(top10["valor"].max()) + 12))
    ax.set_title(titulo, fontsize=12, fontweight="bold", pad=12, loc="left")
    ax.set_xlabel("Índice de Interesse Relativo (0–100)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    fig.text(
        0.01,
        0.01,
        f"Fonte: Google Trends / IBGE | Referência: {periodo_ref} | {marca_rodape}",
        fontsize=8,
        color="#475569",
    )
    plt.tight_layout(rect=[0, 0.04, 1, 1])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_path)
    plt.close(fig)


def build_trends_gold(config: dict) -> list[dict]:
    silver_path = SILVER_DIR / "serie_historica_trends.csv"
    if not silver_path.exists():
        return []
    df = pd.read_csv(silver_path, dtype={"codigo_ibge": str})
    marca_rodape = config.get("projeto", {}).get("marca_rodape", "br-data-radar")
    manifesto_items: list[dict] = []

    for estudo in config.get("estudos_trends", []):
        estudo_id = estudo["estudo_id"]
        termo_principal = estudo["termos"][0]
        ind_uf = f"interesse_uf_{slugify(termo_principal)}"
        ind_sem = f"interesse_semanal_{slugify(termo_principal)}"

        df_uf = df[(df["estudo_id"] == estudo_id) & (df["indicador"] == ind_uf)].copy()
        df_sem = df[(df["estudo_id"] == estudo_id) & (df["indicador"] == ind_sem)].copy()
        if df_uf.empty:
            continue

        ultimo_periodo_uf = str(df_uf["periodo_referencia"].max())
        df_uf_latest = (
            df_uf[df_uf["periodo_referencia"] == ultimo_periodo_uf]
            .sort_values("valor", ascending=False)
            .reset_index(drop=True)
        )

        df_sem_sorted = df_sem.sort_values("periodo_referencia")
        serie_recente = [
            {"periodo_referencia": str(r["periodo_referencia"]), "valor": float(r["valor"])}
            for _, r in df_sem_sorted.tail(12).iterrows()
        ]

        valor_atual = serie_recente[-1]["valor"] if serie_recente else 0.0
        valor_anterior = serie_recente[-2]["valor"] if len(serie_recente) >= 2 else None
        variacao_pct = (
            round(((valor_atual - valor_anterior) / valor_anterior) * 100, 1)
            if valor_anterior and valor_anterior > 0
            else None
        )

        coletado_em = str(df_uf_latest.iloc[0]["coletado_em"])
        janela_dias = int(estudo.get("janela_frescor_dias", 14))
        valido_ate = (datetime.now().date() + timedelta(days=janela_dias)).isoformat()

        ranking_local = [
            {
                "posicao": idx + 1,
                "codigo_ibge": str(r["codigo_ibge"]),
                "nome": str(r["nome_geo"]),
                "uf": str(r["uf"]),
                "valor": float(r["valor"]),
                "valor_per_capita": None,
                "variacao_anterior_pct": None,
            }
            for idx, r in df_uf_latest.iterrows()
        ]

        top1 = ranking_local[0]
        gatilhos = [
            {
                "regra_disparo": "lider_interesse_estadual",
                "codigo_ibge": top1["codigo_ibge"],
                "local": top1["nome"],
                "uf": top1["uf"],
                "metrica": ind_uf,
                "valor": top1["valor"],
                "variacao_pct": variacao_pct,
                "angulo_factual": (
                    f"{top1['nome']} ({top1['uf']}) lidera o interesse proporcional por "
                    f"'{termo_principal}' no Brasil (índice {top1['valor']:.0f}/100) em {ultimo_periodo_uf}."
                ),
            }
        ]

        chart_rel = f"charts/{estudo_id}_ranking_uf.png"
        render_ranking_chart(
            df_uf_latest,
            f"Top 10 Estados: '{termo_principal}' ({ultimo_periodo_uf})",
            ultimo_periodo_uf,
            marca_rodape,
            GOLD_DIR / chart_rel,
        )

        pacote = {
            "versao_schema": "1.0.0",
            "estudo_id": estudo_id,
            "titulo_tecnico": estudo["titulo_tecnico"],
            "pilar_editorial": estudo["pilar_editorial"],
            "controle_temporal": {
                "periodo_referencia": ultimo_periodo_uf,
                "granularidade": "mensal",
                "coletado_em": coletado_em,
                "valido_para_noticia_ate": valido_ate,
                "status_frescor": "fresco_noticia_rapida",
            },
            "rastreabilidade": {
                "fonte_primaria": "Google Trends",
                "intermediario": "IBGE Localidades + trendspy",
                "metodologia_curta": "Índice relativo (0-100) por UF normalizado pelo Google Trends nos últimos 12 meses.",
                "citacao_pronta": f"Fonte: Google Trends (referência {ultimo_periodo_uf}), cruzado com códigos IBGE.",
                "arquivo_bronze_origem": str(df_uf_latest.iloc[0]["fonte_tabela"]),
            },
            "resumo_nacional": {
                "valor_atual": valor_atual,
                "valor_periodo_anterior": valor_anterior,
                "variacao_mensal_pct": variacao_pct,
                "variacao_anual_pct": None,
                "unidade": "indice_0_100",
            },
            "gatilhos_noticia_rapida": gatilhos,
            "ranking_local": ranking_local,
            "serie_historica_recente": serie_recente,
            "ativos_visuais": [
                {
                    "tipo": "ranking_barras_png",
                    "caminho_relativo": chart_rel,
                    "alt_text": f"Gráfico dos 10 estados com maior interesse em {termo_principal} ({ultimo_periodo_uf})",
                }
            ],
        }

        validate_json(pacote, "gold_pacote_automacao.schema.json")
        out_json = GOLD_DIR / estudo_id / "latest.json"
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"[ok] Gold validado -> {estudo_id}/latest.json + {chart_rel}")

        manifesto_items.append(
            {
                "estudo_id": estudo_id,
                "titulo": estudo["titulo_tecnico"],
                "ultimo_periodo_referencia": ultimo_periodo_uf,
                "status_frescor": "fresco_noticia_rapida",
                "caminho_latest_json": f"{estudo_id}/latest.json",
                "caminho_serie_silver": "../03_dados_tratados/serie_historica_trends.csv",
                "frequencia_atualizacao": "semanal",
            }
        )

    return manifesto_items


def build_querido_diario_gold() -> None:
    qd_silver = SILVER_DIR / "radar_querido_diario.csv"
    if not qd_silver.exists():
        return
    with qd_silver.open("r", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    pacote = {
        "atualizado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "total_alertas": len(rows),
        "fonte": "Diários Oficiais Municipais via Querido Diário / Open Knowledge Brasil (CC BY 4.0)",
        "nota_editorial": "Uso como radar de pautas. Revisar PDF oficial, prazos e LGPD antes de publicar.",
        "alertas": rows[:50],
    }
    out_path = GOLD_DIR / "noticias_rapidas_querido_diario.json"
    out_path.write_text(json.dumps(pacote, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[ok] Gold Notícias Rápidas -> {out_path.name} ({len(rows)} alertas)")


def main() -> None:
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    config = load_config()

    manifesto_items = build_trends_gold(config)
    build_querido_diario_gold()

    manifesto = {
        "atualizado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
        "url_publica_base": config.get("projeto", {}).get("site_url", ""),
        "estudos": manifesto_items,
    }
    validate_json(manifesto, "manifesto_catalogo.schema.json")
    manifesto_path = GOLD_DIR / "manifesto.json"
    manifesto_path.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[ok] Manifesto validado -> {manifesto_path.name}")


if __name__ == "__main__":
    main()
