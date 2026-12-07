# Setup local

## Requisitos

- Python **3.12 ou superior** (para desenvolver, use o **3.14**: o projeto fixa a versão em `.python-version`; com `pyenv` ela é selecionada automaticamente).
- [Poetry](https://python-poetry.org) 2.x. Use **apenas** o Poetry para gerenciar o ambiente e as dependências.

## Instalação

```bash
# Uma vez por máquina: manter o .venv dentro do projeto
poetry config virtualenvs.in-project true

# Selecionar o Python 3.14 (ajuste o caminho se necessário)
poetry env use python3.14

# Instalar produção + desenvolvimento + documentação
poetry install --with dev,docs
```

Grupos de dependências:

| Grupo | Pacotes |
|---|---|
| produção | `httpx`, `polars`, `duckdb`, `pydantic-settings` |
| `dev` | `ruff`, `pytest`, `pytest-cov`, `pytest-mock`, `respx`, `taskipy` |
| `docs` | `mkdocs-material`, `mkdocstrings[python]` |

## Variáveis de ambiente

Todas são opcionais. Copie `.env.example` para `.env` para alterar algum valor; o `.env`
não é versionado. A API histórica da OpenF1 não exige credenciais.

| Variável | Padrão | Descrição |
|---|---|---|
| `OPENF1_BASE_URL` | `https://api.openf1.org/v1` | URL base da API |
| `F1_DATA_DIR` | `data` | Diretório raiz dos arquivos Parquet |
| `F1_DUCKDB_PATH` | `data/f1.duckdb` | Arquivo DuckDB com as views |
| `HTTP_TIMEOUT` | `30` | Timeout de cada requisição (s), maior que 0 |
| `HTTP_MAX_RETRIES` | `3` | Novas tentativas após 429, 5xx ou falha de rede |
| `REQUEST_INTERVAL_SECONDS` | `0.5` | Intervalo mínimo entre chamadas à API (s) |

## Comandos de qualidade

Atalhos com `taskipy` (definidos em `[tool.taskipy.tasks]` no `pyproject.toml`):

| Comando | Executa |
|---|---|
| `poetry run task lint` | `ruff check --fix .` e `ruff format .` |
| `poetry run task test` | `pytest --cov=src/f1 --cov-report=term-missing --cov-fail-under=50` |
| `poetry run task docs` | `mkdocs build --strict` |

Comandos equivalentes, sem atalho:

```bash
poetry run ruff check --fix .
poetry run ruff format .
poetry run pytest --cov=src/f1 --cov-report=term-missing --cov-fail-under=50
poetry run mkdocs build --strict
```

Os testes unitários não acessam a rede: as chamadas HTTP são simuladas com `respx` e
os arquivos são gravados em diretórios temporários (`tmp_path`).
