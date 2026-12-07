# F1: pipeline de dados OpenF1

Pipeline ETL em Python que extrai dados históricos de Fórmula 1 (2023 em diante) da
[OpenF1](https://openf1.org), normaliza os dados com `polars` e grava em Parquet
particionado, com views no DuckDB para análise.

> A OpenF1 é um projeto não oficial, sem ligação com as empresas da Fórmula 1.

## Setup rápido

Requisitos: Python 3.12 ou superior (3.14 recomendado) e [Poetry](https://python-poetry.org) 2.x.

```bash
poetry config virtualenvs.in-project true
poetry install --with dev,docs
cp .env.example .env   # opcional: todas as variáveis têm valor padrão
```

## Uso

```bash
# Todas as temporadas disponíveis na API (2023 até o ano corrente)
poetry run python -m f1

# Um evento (GP) específico
poetry run python -m f1 --year 2024 --meeting-key 1229

# Temporada inteira, só voltas e pit stops
poetry run python -m f1 --year 2024 --endpoint laps --endpoint pit
```

Os arquivos ficam em `data/<endpoint>/year=<ano>/...parquet` e as views em `data/f1.duckdb`:

```bash
duckdb data/f1.duckdb "SELECT driver_number, min(lap_duration) FROM laps GROUP BY ALL"
```

## Dashboard

App Streamlit multipágina (Última corrida, Temporada, Voltas e Data Lake) sobre os Parquet
de `data/`, com filtros globais de temporada, tipo de sessão e Grande Prêmio:

```bash
poetry run streamlit run src/f1/streamlit_app.py
```

Detalhes em [docs/guias/dashboard.md](docs/guias/dashboard.md).

## Desenvolvimento

Atalhos definidos com [taskipy](https://github.com/taskipy/taskipy) (`poetry run task --list`):

```bash
poetry run task lint   # ruff check --fix . && ruff format .
poetry run task test   # pytest com cobertura mínima de 50%
poetry run task docs   # mkdocs build --strict
```

Para ver a documentação localmente: `poetry run mkdocs serve`.

Para rodar lint e formatação a cada commit, ative o [pre-commit](.pre-commit-config.yaml) uma
vez por clone:

```bash
poetry run pre-commit install
poetry run pre-commit run --all-files   # opcional: verifica o projeto inteiro
```

O [CI](.github/workflows/ci.yml) no GitHub Actions roda lint e testes em todo pull request e em
cada push para `main` e `dev`. Na `main`, se tudo passar, publica a documentação no GitHub Pages.

## Documentação

A documentação completa (setup, arquitetura, dicionário de dados e guias) está em
[`docs/`](docs/index.md) e é publicada em
<https://gleicianaalmeida-create.github.io/F1/> com MkDocs Material.

## 📊 Dashboard Interativo (Streamlit)

O projeto conta com uma aplicação multipágina em **Streamlit** e **Plotly** (`Última corrida`, `Temporada`, `Voltas` e `Data Lake`) conectada aos dados tratados do pipeline.

**[Acesse o dashboard online](https://f1-gleiciana.streamlit.app/)**

Para rodar localmente:

```bash
poetry run streamlit run src/f1/streamlit_app.py
```
