# 📡 BR Data Radar

> **Transforme dados públicos brasileiros (IBGE, Querido Diário e Google Trends) em uma API JSON estática + Série Histórica + Gráficos PNG usando apenas GitHub Actions — com R$ 0 de servidor.**

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)
![Arquitetura Medallion](https://img.shields.io/badge/Arquitetura-Bronze%20%E2%86%92%20Silver%20%E2%86%92%20Gold-brightgreen)

Ideal para **jornalismo de dados**, **Digital PR local**, **automações (n8n, Make, bots de Telegram/WhatsApp)** e **portais de conteúdo** que precisam de dados estruturados com **data de referência travada** (anti-"notícia velha").

---

## 🏗️ Como Funciona (Arquitetura Medallion + *Data-as-Code*)

```mermaid
flowchart LR
    F["Fontes Públicas<br/>(IBGE, Querido Diário, Google Trends)"] --> B["02_dados_brutos (BRONZE)<br/>CSVs e JSONs crus imutáveis"]
    B --> S["03_dados_tratados (SILVER)<br/>Série Histórica Idempotente<br/>Chave IBGE + Upsert"]
    S --> G["04_gold_api (GOLD)<br/>manifesto.json + latest.json + PNGs<br/>Validados com JSON Schema"]
    G --> D["Consumo Direto<br/>(GitHub Raw ou AWS S3 + CDN)"]
```

### Por que usar este template?
* **Zero servidor e zero API paga:** roda 100% no seu PC ou no GitHub Actions gratuito.
* **Série Histórica real (idempotente):** `transformar_silver.py` faz *upsert* por `registro_id` — você pode rodar 10x por dia sem duplicar linhas.
* **Anti-"notícia velha":** todo pacote Gold traz `periodo_referencia`, `coletado_em` e `status_frescor` (`fresco_noticia_rapida` vs `evergreen_digital_pr`).
* **Radar de Diários Oficiais:** usa a API pública do **Querido Diário (OKBR)** com operadores booleanos (`+`, `|`, `*`), retry automático e atribuição **CC BY 4.0**.
* **Pronto para escalar:** suporta publicação opcional para **AWS S3 + CDN** (`Cache-Control` otimizado) e extensão para **Base dos Dados** (CAGED, RAIS, CNPJ/MEI).

---

## 🚀 Rode em 3 Minutos (Sem Cartão ou Chaves de API)

```bash
git clone https://github.com/seu-usuario/br-data-radar.git
cd br-data-radar

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# 1. Coletar tabela mestra do IBGE (UFs + População)
python scripts/coletar_ibge_base.py

# 2. Coletar Diários Oficiais recentes (piloto de capitais)
python scripts/coletar_querido_diario.py --apenas-piloto --dias 7 --size 5

# 3. Coletar Google Trends em lote
python scripts/coletar_trends.py --lote

# 4. Gerar Série Histórica (Silver) e API Estática + Gráficos (Gold)
python scripts/transformar_silver.py
python scripts/gerar_gold.py
```

Pronto! Os arquivos prontos para suas automações estarão em `04_gold_api/`:
* `04_gold_api/manifesto.json` — Índice mestre de todos os estudos ativos.
* `04_gold_api/<estudo_id>/latest.json` — Ranking por UF, variação, citação pronta e gatilhos.
* `04_gold_api/noticias_rapidas_querido_diario.json` — Radar de editais/atos municipais recentes.
* `04_gold_api/charts/*.png` — Gráficos limpos prontos para publicação.

---

## 📊 Exemplo de Saída (Gráfico + JSON Gold)

![Exemplo de Ranking por Estado](./docs/exemplo_ranking_uf.png)

Trecho de `04_gold_api/<estudo_id>/latest.json`:
```json
{
  "estudo_id": "trends_emprego_vs_mei",
  "controle_temporal": {
    "periodo_referencia": "2026-11",
    "status_frescor": "fresco_noticia_rapida",
    "valido_para_noticia_ate": "2026-12-10"
  },
  "gatilhos_noticia_rapida": [
    {
      "regra_disparo": "lider_interesse_estadual",
      "uf": "SP",
      "valor": 100
    }
  ]
}
```

---

## ☁️ Extensões Opcionais

### 1. Publicar Camada Gold no AWS S3 + CDN
Se você já usa **AWS S3 + CloudFront/CDN**, basta configurar os Secrets no GitHub (`AWS_S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`). O [workflow](./.github/workflows/pipeline_dados.yml) sincroniza automaticamente apenas `04_gold_api/` com `Cache-Control` separado para JSON (`300s`) e imagens (`86400s`).

Para testar localmente sem enviar nada:
```bash
python scripts/publicar_s3.py --dry-run
```

### 2. Conectar a Base dos Dados (CAGED, RAIS, CNPJ/MEI)
Instale `pip install -r requirements-extras.txt`, crie um projeto gratuito no Google Cloud (BigQuery Sandbox — 1 TB grátis/mês) e adicione seus coletores SQL na pasta `scripts/`.

---

## ⚖️ Licenças e Boas Práticas
* **Código-fonte:** Licença [MIT](./LICENSE).
* **Dados públicos:** Respeite as licenças das fontes originais — em especial o **Querido Diário / Open Knowledge Brasil (CC BY 4.0)**, citando o Diário Oficial do município e a plataforma.
* **SEO & LGPD:** Use o radar de Diários Oficiais para **descobrir pautas**, revisando prazos, PDFs oficiais e dados pessoais antes de publicar.
