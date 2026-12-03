---
name: python-data-engineering-standards
description: Regras obrigatórias, padrões de arquitetura e boas práticas de desenvolvimento Python (Poetry, Ruff, pytest, MkDocs) para o time de Engenharia de Dados. Aplique em qualquer tarefa que crie, altere, teste ou documente código neste repositório.
---

# Padrões de Engenharia de Dados em Python

> **Nota sobre nomes:** neste documento, `projeto` é o nome genérico do pacote Python.
> **Neste repositório o pacote se chama `f1`**: leia `src/projeto/` como `src/f1/` e
> `--cov=src/projeto` como `--cov=src/f1`. Os comandos da seção 4 já usam o nome real.

---

## 1. Propósito e Escopo

Este arquivo é o guia técnico de referência para **agentes de IA e desenvolvedores** que
trabalham neste repositório. Ele define as ferramentas, a arquitetura e os critérios de
qualidade que todo código precisa seguir.

**Quando aplicar:** sempre. Em qualquer tarefa que:

- crie, altere ou remova código em `src/` ou `tests/`;
- adicione, remova ou atualize dependências;
- altere configurações (`pyproject.toml`, `mkdocs.yml`);
- crie ou atualize documentação em `docs/`.

**Como aplicar:**

1. Leia as **Regras Inegociáveis** (seção 2) antes de começar.
2. Respeite a **Estrutura de Diretórios** (seção 3) ao criar arquivos.
3. Use apenas os **Comandos Padrão** (seção 4) para instalar, validar, testar e documentar.
4. Só declare a tarefa concluída depois de passar por todo o **Checklist de DoD** (seção 5).

Se uma instrução de tarefa entrar em conflito com este documento, pare e peça
esclarecimento em vez de violar uma regra silenciosamente.

---

## 2. Regras Inegociáveis

### 2.1 Gerenciamento de pacotes e ambiente virtual (Poetry)

**SEMPRE:**

- Use **exclusivamente o Poetry** para criar o ambiente virtual e gerenciar dependências.
- Mantenha o ambiente virtual **dentro do projeto** (`.venv/`), configurado com
  `poetry config virtualenvs.in-project true`.
- Separe as dependências por grupo:
  - produção: `poetry add <pacote>`
  - desenvolvimento (lint, testes): `poetry add --group dev <pacote>`
  - documentação: `poetry add --group docs <pacote>`
- Versione **sempre** o `pyproject.toml` **e** o `poetry.lock` juntos.
- Execute todo comando do projeto via `poetry run <comando>` (ou dentro do ambiente
  ativado com `poetry env activate`).

**NUNCA:**

- ❌ `pip install`, `pip uninstall`, `pip freeze` ou `requirements.txt` como fonte de verdade.
- ❌ Editar manualmente a seção de dependências do `pyproject.toml` sem rodar `poetry lock`
  em seguida. Prefira sempre `poetry add` / `poetry remove`.
- ❌ Editar o `poetry.lock` à mão.
- ❌ Executar `python`, `pytest`, `ruff` ou `mkdocs` do Python global do sistema.
- ❌ Versionar a pasta `.venv/`.

### 2.2 Arquitetura e modularidade (`src/projeto`)

**SEMPRE:**

- Siga o **layout `src`**: todo código-fonte fica em `src/projeto/`; todo teste fica em
  `tests/`, espelhando a estrutura de `src/projeto/`.
- Separe responsabilidades em módulos distintos, no padrão de pipelines de dados:

  | Módulo | Responsabilidade | Pode depender de |
  |---|---|---|
  | `config/` | Leitura de variáveis de ambiente, settings, constantes | — |
  | `extract/` | Ingestão: chamadas a APIs, leitura de arquivos e bancos de origem | `config`, `utils` |
  | `transform/` | Limpeza, validação, regras de negócio. **Funções puras**, sem I/O | `config`, `utils` |
  | `load/` | Persistência: escrita em banco, data lake, arquivos | `config`, `utils` |
  | `utils/` | Logging, helpers genéricos e reutilizáveis | `config` |
  | `pipelines/` | Orquestração: compõe extract → transform → load | todos os anteriores |

- Mantenha o fluxo de dependência **em uma direção**: `transform` nunca importa de `extract`
  ou `load`; apenas `pipelines` conhece todas as camadas.
- Escreva funções pequenas, com uma única responsabilidade, testáveis isoladamente.
- Coloque o ponto de entrada (CLI) em `__main__.py` ou `pipelines/`, nunca na lógica de negócio.

**NUNCA:**

- ❌ Scripts monolíticos que misturam extração, transformação e carga no mesmo arquivo ou função.
- ❌ Código executado no momento do `import` (chamadas de rede, leitura de arquivo, conexões).
- ❌ Código-fonte fora de `src/projeto/` (exceto `tests/`, `docs/` e arquivos de configuração).

### 2.3 Boas práticas de Python moderno

**Tipagem estática obrigatória.** Toda função e método tem type hints em **todos** os
parâmetros e no **retorno** (inclusive `-> None`). Use a sintaxe moderna: `list[str]`,
`dict[str, int]`, `X | None`.

**Docstrings obrigatórias** em módulos, classes e funções públicas, no **padrão Google**:

```python
def calcular_tempo_medio_volta(voltas: list[float], descartar_outliers: bool = True) -> float:
    """Calcula o tempo médio de volta de um piloto.

    Args:
        voltas: Tempos de volta em segundos.
        descartar_outliers: Se True, remove voltas acima de 1,5x a mediana.

    Returns:
        Tempo médio em segundos.

    Raises:
        ValueError: Se a lista de voltas estiver vazia.
    """
```

**Tratamento explícito de exceções:**

- Capture exceções **específicas** (`requests.HTTPError`, `KeyError`, `ValueError`), nunca
  `except:` ou `except Exception:` genérico para esconder erros.
- Adicione contexto e preserve a causa: `raise ExtractionError("...") from exc`.
- Crie exceções de domínio em `projeto/exceptions.py` quando fizer sentido.
- Nunca engula exceções (`except ...: pass`) sem registrar log e justificar em comentário.

**Credenciais e configuração:**

- Leia credenciais, URLs e segredos **somente** de variáveis de ambiente (centralizado em
  `config/`, ex.: `os.environ` ou `pydantic-settings`).
- Forneça um `.env.example` com as chaves necessárias **sem valores reais**.
- ❌ **Nunca** escreva senhas, tokens ou chaves no código, em testes, em logs ou na documentação.
- ❌ **Nunca** versione o arquivo `.env`.

**Logging estruturado:**

- Use o módulo `logging` (ou `structlog`), com um logger por módulo:
  `logger = logging.getLogger(__name__)`.
- Registre eventos com contexto útil (nome do pipeline, endpoint, quantidade de registros,
  duração), usando níveis adequados (`DEBUG`, `INFO`, `WARNING`, `ERROR`).
- Use `logger.exception(...)` dentro de blocos `except` para preservar o traceback.
- ❌ **Nunca** use `print()` em código de produção (`src/`).
- ❌ **Nunca** registre dados sensíveis (credenciais, dados pessoais) em logs.

### 2.4 Qualidade de código (Ruff)

**SEMPRE:**

- Use o **Ruff** como **única** ferramenta de linting, formatação e ordenação de imports.
- Mantenha a configuração no `pyproject.toml`, com a regra `I` (isort) habilitada.
  Configuração mínima recomendada:

  ```toml
  [tool.ruff]
  line-length = 100
  src = ["src", "tests"]

  [tool.ruff.lint]
  select = ["E", "F", "W", "I", "N", "UP", "B", "SIM", "ANN", "D", "T20"]
  ignore = ["D100", "D104"]

  [tool.ruff.lint.pydocstyle]
  convention = "google"

  [tool.ruff.lint.per-file-ignores]
  "tests/**" = ["ANN", "D"]
  ```

  (`ANN` reforça os type hints, `D` as docstrings e `T20` proíbe `print()`.)

- Rode, **antes de todo commit**, nesta ordem:

  ```bash
  poetry run ruff check --fix .
  poetry run ruff format .
  ```

**NUNCA:**

- ❌ Usar `black`, `isort`, `flake8`, `pylint` ou `autopep8` neste repositório.
- ❌ Adicionar `# noqa` sem o código da regra e uma justificativa (ex.: `# noqa: E501 - URL longa`).
- ❌ Fazer commit com erros de lint pendentes.

### 2.5 Testes unitários e cobertura (pytest)

**SEMPRE:**

- Use `pytest` e `pytest-cov` (grupo `dev`) para todos os testes.
- Organize os testes em `tests/` **espelhando** `src/projeto/`
  (ex.: `src/projeto/transform/laps.py` → `tests/transform/test_laps.py`).
- Nomeie arquivos `test_<modulo>.py` e funções `test_<comportamento_esperado>`.
- Garanta **cobertura mínima de 50%** sobre `src/projeto`. A execução **deve falhar** abaixo
  disso (`--cov-fail-under=50`).
- **Isole dependências externas** nos testes unitários:
  - APIs HTTP: `unittest.mock.patch`, `pytest-mock` (`mocker`) ou `responses`/`respx`;
  - bancos de dados: mocks da conexão/repositório ou SQLite em memória;
  - sistema de arquivos: a fixture `tmp_path` do pytest;
  - variáveis de ambiente: a fixture `monkeypatch`.
- Compartilhe fixtures reutilizáveis (payloads de exemplo, DataFrames de teste) em `tests/conftest.py`.
- Cubra caminho feliz, casos de borda (lista vazia, valores nulos) e caminhos de erro.

**NUNCA:**

- ❌ Testes unitários que façam chamadas de rede reais, acessem bancos reais ou escrevam fora de `tmp_path`.
- ❌ Testes que dependam da ordem de execução ou de credenciais reais.
- ❌ Reduzir o limite de cobertura ou marcar testes com `skip` para fazer a suíte passar.

### 2.6 Documentação técnica (MkDocs Material)

**SEMPRE:**

- Use **MkDocs** com o tema **Material for MkDocs** (`mkdocs-material`, grupo `docs`).
  Para gerar referência a partir das docstrings, use `mkdocstrings[python]`.
- Mantenha em `docs/` pelo menos:
  - `index.md`: visão geral do projeto;
  - `setup.md`: setup local (Poetry, variáveis de ambiente);
  - `arquitetura.md`: arquitetura do pipeline (fontes, camadas, destinos, fluxo);
  - `dicionario-de-dados.md`: tabelas/datasets, colunas, tipos, descrição e origem;
  - `guias/`: guias de uso e execução dos pipelines.
- Atualize a documentação **na mesma alteração** que muda comportamento, schema ou setup.
- Registre toda página nova na `nav` do `mkdocs.yml`.
- Valide o build em modo estrito (sem avisos) antes de concluir.

**NUNCA:**

- ❌ Deixar links quebrados ou páginas fora da `nav` (o `--strict` falha nesses casos).
- ❌ Colocar credenciais ou dados sensíveis reais em exemplos da documentação.

---

## 3. Estrutura de Diretórios Esperada

```text
.
├── .env.example               # Variáveis de ambiente necessárias (sem valores reais)
├── .gitignore                 # Inclui .venv/, .env, site/, .coverage, __pycache__/
├── README.md
├── SKILL.md                   # Este arquivo
├── pyproject.toml             # Dependências (Poetry) + config do Ruff, pytest e coverage
├── poetry.lock                # Versionado; nunca editado à mão
├── mkdocs.yml                 # Configuração do MkDocs Material
├── docs/
│   ├── index.md
│   ├── setup.md
│   ├── arquitetura.md
│   ├── dicionario-de-dados.md
│   └── guias/
│       └── executando-pipelines.md
├── src/
│   └── projeto/               # Neste repositório: src/f1/
│       ├── __init__.py
│       ├── __main__.py        # Ponto de entrada (CLI)
│       ├── exceptions.py      # Exceções de domínio
│       ├── config/
│       │   ├── __init__.py
│       │   └── settings.py    # Leitura de variáveis de ambiente
│       ├── extract/
│       │   ├── __init__.py
│       │   └── api_client.py
│       ├── transform/
│       │   ├── __init__.py
│       │   └── rules.py
│       ├── load/
│       │   ├── __init__.py
│       │   └── writer.py
│       ├── pipelines/
│       │   ├── __init__.py
│       │   └── main_pipeline.py
│       └── utils/
│           ├── __init__.py
│           └── logging.py
└── tests/                     # Espelha src/projeto/
    ├── __init__.py
    ├── conftest.py            # Fixtures compartilhadas
    ├── config/
    │   └── test_settings.py
    ├── extract/
    │   └── test_api_client.py
    ├── transform/
    │   └── test_rules.py
    ├── load/
    │   └── test_writer.py
    └── pipelines/
        └── test_main_pipeline.py
```

Os nomes dos arquivos dentro de cada módulo são exemplos; a **separação em camadas** é obrigatória.

---

## 4. Comandos Padrão de Fluxo de Trabalho

### 4.1 Instalação e ambiente

```bash
# Uma vez por máquina: criar o .venv dentro do projeto
poetry config virtualenvs.in-project true

# Instalar todas as dependências (produção + dev + docs)
poetry install --with dev,docs

# Adicionar dependências
poetry add <pacote>                    # produção
poetry add --group dev <pacote>        # lint/testes
poetry add --group docs <pacote>       # documentação

# Remover dependência
poetry remove <pacote>

# Ferramentas base dos grupos (setup inicial)
poetry add --group dev ruff pytest pytest-cov pytest-mock
poetry add --group docs mkdocs-material "mkdocstrings[python]"

# Ativar o ambiente (opcional; prefira poetry run)
poetry env activate
```

### 4.2 Lint e formatação (obrigatório antes de todo commit)

```bash
poetry run ruff check --fix .
poetry run ruff format .

# Verificação sem alterar arquivos (útil em CI)
poetry run ruff check .
poetry run ruff format --check .
```

### 4.3 Testes com cobertura

```bash
# Comando oficial (falha se a cobertura de src/f1 ficar abaixo de 50%)
poetry run pytest --cov=src/f1 --cov-report=term-missing --cov-fail-under=50

# Rodar um arquivo ou teste específico durante o desenvolvimento
poetry run pytest tests/transform/test_rules.py -v
```

Template genérico: `poetry run pytest --cov=src/projeto --cov-report=term-missing --cov-fail-under=50`.

### 4.4 Documentação

```bash
# Servidor local com recarga automática (http://127.0.0.1:8000)
poetry run mkdocs serve

# Build de validação: falha em qualquer aviso
poetry run mkdocs build --strict
```

### 4.5 Execução do pipeline

```bash
poetry run python -m f1
```

---

## 5. Checklist de Definição de Pronto (DoD)

Antes de declarar **qualquer** alteração concluída, o agente ou desenvolvedor deve
verificar **todos** os itens abaixo. Se algum item falhar, a tarefa **não** está pronta:
corrija, ou informe explicitamente o que ficou pendente e por quê.

**Ambiente e dependências**

- [ ] Nenhum `pip install`/`pip freeze` foi usado; dependências novas entraram via `poetry add` no grupo correto.
- [ ] `pyproject.toml` e `poetry.lock` estão consistentes e versionados juntos.

**Arquitetura e código**

- [ ] Todo código novo está em `src/f1/`, na camada correta (`config`, `extract`, `transform`, `load`, `utils`, `pipelines`).
- [ ] Nenhuma camada viola o fluxo de dependência (ex.: `transform` não importa `extract`/`load`).
- [ ] Todas as funções e métodos têm type hints nos parâmetros e no retorno.
- [ ] Funções, classes e módulos públicos têm docstrings no padrão Google.
- [ ] Exceções são tratadas de forma específica e com contexto; nenhuma é engolida em silêncio.
- [ ] Nenhuma credencial, token ou senha no código, nos testes, nos logs ou na documentação; novas variáveis estão no `.env.example`.
- [ ] Não há `print()` em `src/`; o código usa `logging`.

**Qualidade**

- [ ] `poetry run ruff check --fix .` termina sem erros.
- [ ] `poetry run ruff format .` foi executado (e `ruff format --check .` não aponta diferenças).

**Testes**

- [ ] Há testes novos ou atualizados em `tests/`, espelhando os módulos alterados.
- [ ] Chamadas externas (APIs, bancos, sistema de arquivos) estão isoladas com mocks/fixtures.
- [ ] `poetry run pytest --cov=src/f1 --cov-report=term-missing --cov-fail-under=50` passa, com cobertura **≥ 50%**.

**Documentação**

- [ ] `docs/` foi atualizado se a mudança altera comportamento, schema de dados, setup ou arquitetura.
- [ ] O dicionário de dados reflete colunas e tabelas novas ou alteradas.
- [ ] `poetry run mkdocs build --strict` termina sem erros nem avisos.

**Entrega**

- [ ] O resumo da alteração informa o que mudou, os comandos executados e seus resultados reais (inclusive falhas, se houver).
