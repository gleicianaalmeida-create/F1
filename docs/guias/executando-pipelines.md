# Executando os pipelines

## CLI

```bash
poetry run python -m f1 [--year <ano> [--meeting-key <k>]] [--endpoint <nome> ...] [--log-level <nível>]
```

| Argumento | Obrigatório | Descrição |
|---|---|---|
| `--year` | não | Temporada, de 2023 em diante. Padrão: todas as temporadas disponíveis na API, de 2023 até o ano corrente (temporadas futuras só têm calendário e são ignoradas) |
| `--meeting-key` | não | Processa só este evento; exige `--year` |
| `--endpoint` | não | Endpoint por sessão; repita para vários. Padrão: todos (`drivers`, `laps`, `pit`, `stints`, `session_result`, `starting_grid`, `weather`) |
| `--log-level` | não | `DEBUG`, `INFO` (padrão), `WARNING` ou `ERROR` |

`meetings` e `sessions` são sempre gravados, pois o pipeline precisa deles para saber o que buscar.

## Exemplos

```bash
# Todas as temporadas disponíveis
poetry run python -m f1

# Um evento: descubra o meeting_key em https://api.openf1.org/v1/meetings?year=2024
poetry run python -m f1 --year 2024 --meeting-key 1229

# Temporada inteira, só stints e pit stops
poetry run python -m f1 --year 2024 --endpoint stints --endpoint pit

# Mais detalhes no log
poetry run python -m f1 --year 2023 --meeting-key 1141 --log-level DEBUG
```

Um evento faz cerca de 37 chamadas à API (5 sessões × 7 endpoints, mais `meetings` e
`sessions`); uma temporada completa, várias centenas. A API limita o ritmo: ao receber `429`,
o cliente espera o tempo indicado em `Retry-After` (60 s no teste real) e tenta de novo. Por
isso uma temporada leva dezenas de minutos. O limite exato não é documentado; aumentar
`REQUEST_INTERVAL_SECONDS` (com `2`, ficam cerca de 30 chamadas por minuto) tende a reduzir
as esperas longas.

## Saída e códigos de retorno

O log usa o formato `data nível módulo - mensagem | chave=valor ...`, por exemplo:

```text
2026-12-03 10:00:01 INFO f1.pipelines.main_pipeline - Endpoint processado | pipeline=main endpoint=laps session_key=9472 records=1129 duration_s=0.84
```

| Código | Significado |
|---|---|
| `0` | Execução sem falhas |
| `1` | Falha geral (ex.: API fora do ar, `meeting_key` inexistente) ou falha parcial em algum endpoint/sessão; o resumo final lista cada falha |
| `2` | Argumentos inválidos (ex.: `--year 2022`) |

Em caso de falha parcial, basta rodar o mesmo comando de novo: as partições já gravadas são
substituídas, sem duplicação.

## Consultando os dados

Com o [DuckDB CLI](https://duckdb.org/docs/installation/):

```sql
-- duckdb data/f1.duckdb
SELECT d.name_acronym, min(l.lap_duration) AS melhor_volta
FROM laps l
JOIN drivers d USING (session_key, driver_number)
JOIN sessions s USING (session_key)
WHERE s.session_name = 'Race' AND l.year = 2024
GROUP BY ALL
ORDER BY melhor_volta;
```

Ou em Python, dentro do ambiente do projeto:

```python
import duckdb

with duckdb.connect("data/f1.duckdb", read_only=True) as con:
    df = con.execute("SELECT * FROM session_result WHERE qualifying_phase = 3").pl()
```

Os arquivos Parquet também podem ser lidos diretamente, por exemplo com
`polars.scan_parquet("data/laps/**/*.parquet", hive_partitioning=True)`.
