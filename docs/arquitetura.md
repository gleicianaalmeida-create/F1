# Arquitetura

## Visão geral

```text
OpenF1 API ──► extract (httpx) ──► transform (polars, funções puras) ──► load (Parquet / DuckDB)
                  ▲                         ▲                                 ▲
                  └──────────── config (settings, endpoints) · utils (logging) ┘
pipelines/ orquestra todas as camadas · __main__.py é a CLI
```

As dependências seguem uma só direção: `transform` não importa `extract` nem `load`, e
apenas `pipelines` conhece todas as camadas.

| Módulo | Responsabilidade |
|---|---|
| `f1.config.settings` | Configurações lidas do ambiente com `pydantic-settings` |
| `f1.config.endpoints` | Endpoints do MVP: chave de partição, chave natural e campos descontinuados |
| `f1.exceptions` | `F1Error` e as exceções de cada camada |
| `f1.utils.logging` | Logging estruturado (`chave=valor`) |
| `f1.extract.api_client` | `OpenF1Client`: filtros, retry com backoff e intervalo entre chamadas |
| `f1.extract.openf1` | `fetch_meetings`, `fetch_sessions`, `fetch_by_session` |
| `f1.transform.schemas` | Schema polars de cada endpoint |
| `f1.transform.rules` | Regras puras: tipagem, normalização e deduplicação |
| `f1.transform.standings` | Pontos, classificação do campeonato e vencedores |
| `f1.load.writer` | Escrita atômica e idempotente em Parquet particionado |
| `f1.load.duckdb_catalog` | Uma view DuckDB por endpoint, em arquivo (pipeline) ou em memória (dashboard) |
| `f1.pipelines.main_pipeline` | Orquestração do fluxo |
| `f1.__main__` | CLI (`argparse`) |
| `f1.streamlit_app` | Entrada do dashboard: navegação e filtros globais |
| `f1.app` | Apoio do dashboard: consultas DuckDB com cache, filtros, tabelas e gráficos |
| `f1.app_pages` | Uma página do dashboard por arquivo (scripts executados pelo Streamlit) |

## Fluxo

1. **Eventos**: `GET /meetings?year=<ano>`. Eventos com `is_cancelled` são ignorados; com
   `--meeting-key`, só o evento pedido segue.
2. **Sessões**: `GET /sessions?meeting_key=<k>` para cada evento. Sessões canceladas são ignoradas.
3. **Dados por sessão**: `GET /<endpoint>?session_key=<k>` para cada endpoint selecionado.
4. **Transformação** (`transform_records`):
    - remove campos descontinuados (`drivers.country_code`, `pit.pit_duration`);
    - em `session_result`, explode os arrays `[Q1, Q2, Q3]` da classificação e separa
      `gap_to_leader` em segundos e `laps_behind`;
    - aplica o schema: datas ISO 8601 viram `Datetime` em UTC, colunas ausentes ficam nulas e
      colunas desconhecidas são descartadas;
    - remove duplicatas pela chave natural, mantendo a última ocorrência.
5. **Carga**: um arquivo por partição, gravado em arquivo temporário e trocado de uma vez.
6. **Catálogo**: `CREATE OR REPLACE VIEW` no DuckDB para cada endpoint que tem arquivos.

## Layout dos dados

```text
data/
├── f1.duckdb
├── meetings/year=2024/meeting_key=1229.parquet
├── sessions/year=2024/meeting_key=1229.parquet
├── laps/year=2024/session_key=9472.parquet
└── ...
```

As views leem os arquivos com `read_parquet(..., hive_partitioning = true, union_by_name = true)`,
então a coluna `year` vem do diretório e arquivos com colunas diferentes são combinados pelo nome.

## Idempotência

Cada partição corresponde a um evento ou a uma sessão e é **substituída** a cada execução.
Rodar o mesmo comando duas vezes produz o mesmo resultado. Sessões sem dados em um endpoint
(por exemplo, `starting_grid` em um treino) não geram arquivo.

## Erros e resiliência

| Situação | Comportamento |
|---|---|
| 429 ou 5xx, falha de rede ou timeout | Nova tentativa com backoff exponencial (respeita `Retry-After`) |
| 404 com `No results found` | Tratado como resultado vazio |
| Outro 4xx, JSON inválido ou resposta que não é lista | `ExtractionError` |
| Valor que não converte para o schema | `TransformError` |
| Falha ao gravar Parquet ou criar views | `LoadError` |

A falha de um endpoint em uma sessão (ou de um evento) é registrada no log e no resumo,
e o pipeline segue para o próximo item. Ao final, a CLI sai com código `1` se houve falhas.
A falha ao buscar a lista de eventos interrompe a execução.

## Decisões

| Tema | Decisão |
|---|---|
| Destino | Parquet particionado em `data/` + views no DuckDB |
| Cliente HTTP | `httpx` (testes com `respx`) |
| Transformação | `polars` |
| Configuração | `pydantic-settings` |
| Ritmo | A OpenF1 não documenta rate limit: intervalo configurável entre chamadas e respeito ao `Retry-After` |

!!! note "Rate limit observado"
    No smoke test de 03/12/2026, a API respondeu `429` com `Retry-After: 60` depois de cerca de
    35 chamadas em 17 segundos. O cliente esperou os 60 s e seguiu sem falhas.
