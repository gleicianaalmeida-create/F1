# Plano do projeto F1: pipeline de dados OpenF1

> Baseado em [`doc_api.md`](doc_api.md) (resumo da API OpenF1) e [`SKILL.md`](SKILL.md) (padrões obrigatórios do time).

## 1. Objetivo

Construir um pipeline ETL em Python que extrai dados históricos (2023 em diante) da OpenF1
(`https://api.openf1.org/v1`), normaliza os dados e grava em Parquet, com uma camada DuckDB
para análise. A execução é feita com `poetry run python -m f1` e segue integralmente o `SKILL.md`.

**Decisões tomadas**

| Tema | Decisão |
|---|---|
| Destino | Parquet particionado em `data/` + views no DuckDB |
| Cliente HTTP | `httpx` (testes com `respx`) |
| Transformação | `polars` |
| Configuração | `pydantic-settings` |

## 2. Escopo

- **Dentro (MVP):** `meetings`, `sessions`, `drivers`, `laps`, `pit`, `stints`, `session_result`,
  `starting_grid`, `weather`. Extração por ano, meeting ou sessão, com carga incremental idempotente.
- **Fora (backlog):** `car_data` e `location` (~3,7 Hz, alto volume), `position`, `intervals`,
  `overtakes`, `race_control`, `championship_drivers`, `championship_teams`, `team_radio` e
  dados em tempo real (exigem assinatura paga).

## 3. Arquitetura

Camadas do `SKILL.md`, com dependência em uma só direção:

```text
config ──► extract (httpx) ──► transform (polars, funções puras) ──► load (Parquet / DuckDB)
   └──────────── utils (logging) ────────────┘
pipelines/ orquestra todas as camadas · __main__.py é a CLI
```

| Arquivo | Responsabilidade |
|---|---|
| `src/f1/config/settings.py` | `pydantic-settings`: `OPENF1_BASE_URL`, `F1_DATA_DIR`, `F1_DUCKDB_PATH`, `HTTP_TIMEOUT`, `HTTP_MAX_RETRIES`, `REQUEST_INTERVAL_SECONDS` |
| `src/f1/config/endpoints.py` | Constantes: endpoints do MVP, chave de partição e chave natural de cada um |
| `src/f1/exceptions.py` | `F1Error`, `ExtractionError`, `TransformError`, `LoadError` |
| `src/f1/utils/logging.py` | `configure_logging()` com contexto estruturado (pipeline, endpoint, registros, duração) |
| `src/f1/extract/api_client.py` | `OpenF1Client.get(endpoint, **filtros) -> list[dict]`: filtros repetidos (`driver_number=4&driver_number=81`), operadores (`>=`, `<`), retry com backoff em 429/5xx e intervalo entre chamadas |
| `src/f1/extract/openf1.py` | `fetch_meetings(year)`, `fetch_sessions(meeting_key)`, `fetch_by_session(endpoint, session_key)` |
| `src/f1/transform/schemas.py` | Schemas polars por endpoint (tipos explícitos; datas ISO 8601 → `Datetime(UTC)`) |
| `src/f1/transform/rules.py` | Funções puras: `to_dataframe`; normalização de `gap_to_leader` (`"+1 LAP"` → valor numérico + `laps_behind`); explosão dos arrays Q1/Q2/Q3 de `session_result`; remoção dos campos descontinuados (`country_code`, `pit_duration`); deduplicação pela chave natural |
| `src/f1/load/writer.py` | `write_parquet(df, endpoint, partition)` em `data/<endpoint>/year=<y>/session_key=<k>.parquet`, sobrescrevendo a partição (idempotente) |
| `src/f1/load/duckdb_catalog.py` | `refresh_views(db_path, data_dir)`: uma view por endpoint com `read_parquet(..., hive_partitioning=true)` |
| `src/f1/pipelines/main_pipeline.py` | `run(year, meeting_key=None, endpoints=MVP)`: meetings → sessions → endpoints por sessão → load → refresh das views |
| `src/f1/__main__.py` | CLI (`argparse`): `--year`, `--meeting-key`, `--endpoint` (repetível), `--log-level` |

Os testes espelham essa estrutura em `tests/` (ex.: `tests/extract/test_api_client.py`), com
fixtures compartilhadas em `tests/conftest.py`.

## 4. Fases de implementação

### Fase 1: Setup
```bash
poetry config virtualenvs.in-project true
poetry add httpx polars duckdb pydantic-settings
poetry add --group dev ruff pytest pytest-cov pytest-mock respx
poetry add --group docs mkdocs-material "mkdocstrings[python]"
```
- Configurar Ruff, pytest e coverage no `pyproject.toml` (bloco da seção 2.4 do `SKILL.md`, `--cov-fail-under=50`).
- Criar `.gitignore` (`.venv/`, `.env`, `site/`, `.coverage`, `__pycache__/`, `data/`, `*.duckdb`) e `.env.example` sem valores reais.
- Conferir o e-mail do autor no `pyproject.toml` (está `gamil.com`).
- Confirmar que `polars` e `duckdb` têm wheels para Python 3.14.

### Fase 2: Base
`config/`, `exceptions.py` e `utils/logging.py`, com testes usando `monkeypatch` para as variáveis de ambiente.

### Fase 3: Extract
`OpenF1Client` e as funções de `openf1.py`. Testes com `respx`: sucesso, filtros repetidos,
retry em 429/500, falha final como `ExtractionError` e resposta vazia.

### Fase 4: Transform
Schemas e regras. Testes com payloads de exemplo cobrindo lista vazia, nulos, `+1 LAP` e os arrays da classificação.

### Fase 5: Load
Parquet + DuckDB. Testes com `tmp_path`: escrita, reescrita idempotente e leitura pelas views.

### Fase 6: Pipeline e CLI
Orquestração com as camadas mockadas e teste do `__main__` com argumentos.

### Fase 7: Documentação (MkDocs Material)
`docs/index.md`, `docs/setup.md`, `docs/arquitetura.md`, `docs/dicionario-de-dados.md` (uma tabela
por endpoint: coluna, tipo, descrição, origem), `docs/guias/executando-pipelines.md` e referência
via `mkdocstrings`. Todas as páginas na `nav` do `mkdocs.yml`.

### Fase 8: README
Visão geral, setup rápido e link para a documentação.

## 5. Pontos de atenção (do `doc_api.md`)

- Só há dados de 2023 em diante: validar `--year >= 2023`.
- `pit.stop_duration` só existe a partir do GP dos EUA de 2024: coluna anulável.
- `laps.segments_sector_*` não vem preenchido em corridas: coluna anulável.
- `session_result.duration` e `gap_to_leader` são arrays na classificação e escalares nas outras sessões.
- `meetings` e `sessions` são atualizados à meia-noite UTC; sessões com `is_cancelled` são ignoradas.
- A documentação não informa rate limit: usar intervalo configurável entre chamadas e backoff.

## 6. Definição de Pronto

Checklist da seção 5 do `SKILL.md`, com estes comandos passando:

```bash
poetry run ruff check --fix .
poetry run ruff format --check .
poetry run pytest --cov=src/f1 --cov-report=term-missing --cov-fail-under=50
poetry run mkdocs build --strict
poetry run python -m f1 --year 2024 --meeting-key <meeting_key>   # smoke test real, fora da suíte unitária
```

## 7. Backlog pós-MVP

- Endpoints de corrida: `position`, `intervals`, `overtakes`, `race_control`, campeonatos.
- Telemetria (`car_data`, `location`) extraída em janelas de tempo.
- CI no GitHub Actions com lint, testes e build da documentação.
