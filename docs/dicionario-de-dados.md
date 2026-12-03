# Dicionário de dados

Cada endpoint vira uma tabela (view no DuckDB) com o mesmo nome. Todas as views têm também a
coluna `year` (`BIGINT`), vinda da partição `year=<ano>`.

Convenções:

- **Tipo**: tipo polars gravado no Parquet (`Int64` = `BIGINT` no DuckDB, `Float64` = `DOUBLE`,
  `String` = `VARCHAR`, `Datetime(UTC)` = `TIMESTAMP WITH TIME ZONE`).
- **Origem**: campo da OpenF1 de onde a coluna vem. *Derivada* indica coluna calculada pelo pipeline.
- Todas as colunas aceitam nulo; as observações destacam os casos em que o nulo é esperado.

## `meetings`

Eventos (GPs e testes). Partição: `meetings/year=<ano>/meeting_key=<k>.parquet`. Chave natural: `meeting_key`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `meeting_key` | Int64 | Identificador do evento | `meetings.meeting_key` |
| `meeting_name` | String | Nome do evento | `meetings.meeting_name` |
| `meeting_official_name` | String | Nome oficial | `meetings.meeting_official_name` |
| `year` | Int64 | Temporada | `meetings.year` |
| `date_start` | Datetime(UTC) | Início do evento | `meetings.date_start` |
| `date_end` | Datetime(UTC) | Fim do evento | `meetings.date_end` |
| `gmt_offset` | String | Fuso local (ex.: `03:00:00`) | `meetings.gmt_offset` |
| `is_cancelled` | Boolean | Evento cancelado (sempre falso: cancelados são ignorados) | `meetings.is_cancelled` |
| `location` | String | Cidade | `meetings.location` |
| `country_key` | Int64 | Identificador do país | `meetings.country_key` |
| `country_code` | String | Código do país (3 letras) | `meetings.country_code` |
| `country_name` | String | Nome do país | `meetings.country_name` |
| `country_flag` | String | URL da bandeira | `meetings.country_flag` |
| `circuit_key` | Int64 | Identificador do circuito | `meetings.circuit_key` |
| `circuit_short_name` | String | Nome curto do circuito | `meetings.circuit_short_name` |
| `circuit_type` | String | `Permanent`, `Temporary - Street` ou `Temporary - Road` | `meetings.circuit_type` |
| `circuit_image` | String | URL da imagem do circuito | `meetings.circuit_image` |
| `circuit_info_url` | String | URL com informações do circuito | `meetings.circuit_info_url` |

## `sessions`

Sessões de cada evento. Partição: `sessions/year=<ano>/meeting_key=<k>.parquet`. Chave natural: `session_key`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `session_key` | Int64 | Identificador da sessão | `sessions.session_key` |
| `meeting_key` | Int64 | Evento da sessão | `sessions.meeting_key` |
| `session_name` | String | `Practice 1`, `Qualifying`, `Race`... | `sessions.session_name` |
| `session_type` | String | `Practice`, `Qualifying` ou `Race` | `sessions.session_type` |
| `year` | Int64 | Temporada | `sessions.year` |
| `date_start` | Datetime(UTC) | Início da sessão | `sessions.date_start` |
| `date_end` | Datetime(UTC) | Fim da sessão | `sessions.date_end` |
| `gmt_offset` | String | Fuso local | `sessions.gmt_offset` |
| `is_cancelled` | Boolean | Sessão cancelada (sempre falso: canceladas são ignoradas) | `sessions.is_cancelled` |
| `location` | String | Cidade | `sessions.location` |
| `country_key` | Int64 | Identificador do país | `sessions.country_key` |
| `country_code` | String | Código do país | `sessions.country_code` |
| `country_name` | String | Nome do país | `sessions.country_name` |
| `circuit_key` | Int64 | Identificador do circuito | `sessions.circuit_key` |
| `circuit_short_name` | String | Nome curto do circuito | `sessions.circuit_short_name` |

## `drivers`

Pilotos de cada sessão. Partição: `drivers/year=<ano>/session_key=<k>.parquet`. Chave natural: `session_key`, `driver_number`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `meeting_key` | Int64 | Evento | `drivers.meeting_key` |
| `session_key` | Int64 | Sessão | `drivers.session_key` |
| `driver_number` | Int64 | Número do carro | `drivers.driver_number` |
| `first_name` | String | Nome | `drivers.first_name` |
| `last_name` | String | Sobrenome | `drivers.last_name` |
| `full_name` | String | Nome completo | `drivers.full_name` |
| `broadcast_name` | String | Nome exibido na TV | `drivers.broadcast_name` |
| `name_acronym` | String | Sigla de 3 letras (ex.: `VER`) | `drivers.name_acronym` |
| `team_name` | String | Equipe | `drivers.team_name` |
| `team_colour` | String | Cor da equipe (hex `RRGGBB`) | `drivers.team_colour` |
| `headshot_url` | String | URL da foto | `drivers.headshot_url` |

`drivers.country_code` é descontinuado pela API e **não** é gravado.

## `laps`

Dados volta a volta. Partição: `laps/year=<ano>/session_key=<k>.parquet`. Chave natural: `session_key`, `driver_number`, `lap_number`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `meeting_key` | Int64 | Evento | `laps.meeting_key` |
| `session_key` | Int64 | Sessão | `laps.session_key` |
| `driver_number` | Int64 | Número do carro | `laps.driver_number` |
| `lap_number` | Int64 | Número da volta (começa em 1) | `laps.lap_number` |
| `date_start` | Datetime(UTC) | Início aproximado da volta | `laps.date_start` |
| `lap_duration` | Float64 | Tempo da volta (s) | `laps.lap_duration` |
| `duration_sector_1` | Float64 | Tempo do setor 1 (s) | `laps.duration_sector_1` |
| `duration_sector_2` | Float64 | Tempo do setor 2 (s) | `laps.duration_sector_2` |
| `duration_sector_3` | Float64 | Tempo do setor 3 (s) | `laps.duration_sector_3` |
| `i1_speed` | Int64 | Velocidade no intermediário 1 (km/h) | `laps.i1_speed` |
| `i2_speed` | Int64 | Velocidade no intermediário 2 (km/h) | `laps.i2_speed` |
| `st_speed` | Int64 | Velocidade no speed trap (km/h) | `laps.st_speed` |
| `is_pit_out_lap` | Boolean | Volta de saída do pit | `laps.is_pit_out_lap` |
| `segments_sector_1` | List(Int64) | Códigos dos mini-setores do setor 1. Pode vir nulo em corridas | `laps.segments_sector_1` |
| `segments_sector_2` | List(Int64) | Códigos dos mini-setores do setor 2. Pode vir nulo em corridas | `laps.segments_sector_2` |
| `segments_sector_3` | List(Int64) | Códigos dos mini-setores do setor 3. Pode vir nulo em corridas | `laps.segments_sector_3` |

Códigos dos mini-setores: `0` sem dado · `2048` amarelo · `2049` verde · `2051` roxo ·
`2064` pit lane · `2050`, `2052`, `2068` desconhecido.

## `pit`

Passagens pelo pit lane. Partição: `pit/year=<ano>/session_key=<k>.parquet`. Chave natural: `session_key`, `driver_number`, `date`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `meeting_key` | Int64 | Evento | `pit.meeting_key` |
| `session_key` | Int64 | Sessão | `pit.session_key` |
| `driver_number` | Int64 | Número do carro | `pit.driver_number` |
| `date` | Datetime(UTC) | Momento da passagem | `pit.date` |
| `lap_number` | Int64 | Volta do pit stop | `pit.lap_number` |
| `lane_duration` | Float64 | Tempo total no pit lane (s) | `pit.lane_duration` |
| `stop_duration` | Float64 | Tempo parado (s). Nulo antes do GP dos EUA de 2024 | `pit.stop_duration` |

`pit.pit_duration` é descontinuado (igual a `lane_duration`) e **não** é gravado.

## `stints`

Stints e pneus. Partição: `stints/year=<ano>/session_key=<k>.parquet`. Chave natural: `session_key`, `driver_number`, `stint_number`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `meeting_key` | Int64 | Evento | `stints.meeting_key` |
| `session_key` | Int64 | Sessão | `stints.session_key` |
| `driver_number` | Int64 | Número do carro | `stints.driver_number` |
| `stint_number` | Int64 | Número do stint (começa em 1) | `stints.stint_number` |
| `compound` | String | Composto: `SOFT`, `MEDIUM`, `HARD`... | `stints.compound` |
| `lap_start` | Int64 | Primeira volta do stint | `stints.lap_start` |
| `lap_end` | Int64 | Última volta do stint | `stints.lap_end` |
| `tyre_age_at_start` | Int64 | Idade do pneu no início (voltas) | `stints.tyre_age_at_start` |

## `session_result`

Resultado final da sessão. Partição: `session_result/year=<ano>/session_key=<k>.parquet`.
Chave natural: `session_key`, `driver_number`, `qualifying_phase`.

Na classificação a API devolve `duration` e `gap_to_leader` como arrays `[Q1, Q2, Q3]`; o
pipeline grava **uma linha por fase**. Nas demais sessões há uma linha por piloto e
`qualifying_phase` é nulo.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `meeting_key` | Int64 | Evento | `session_result.meeting_key` |
| `session_key` | Int64 | Sessão | `session_result.session_key` |
| `driver_number` | Int64 | Número do carro | `session_result.driver_number` |
| `position` | Int64 | Posição final | `session_result.position` |
| `qualifying_phase` | Int64 | Fase da classificação (1, 2 ou 3). Nulo fora da classificação | Derivada: índice do array |
| `duration` | Float64 | Melhor volta (treino/classificação) ou tempo total (corrida), em segundos | `session_result.duration` |
| `gap_to_leader` | Float64 | Diferença para o líder (s). Nulo quando o piloto levou volta | Derivada de `session_result.gap_to_leader` |
| `laps_behind` | Int64 | Voltas atrás do líder: `0` com gap numérico, `N` em `+N LAP(S)`, nulo sem gap | Derivada de `session_result.gap_to_leader` |
| `number_of_laps` | Int64 | Voltas completadas | `session_result.number_of_laps` |
| `dnf` | Boolean | Não terminou | `session_result.dnf` |
| `dns` | Boolean | Não largou | `session_result.dns` |
| `dsq` | Boolean | Desclassificado | `session_result.dsq` |

## `starting_grid`

Grid de largada. Partição: `starting_grid/year=<ano>/session_key=<k>.parquet`. Chave natural: `session_key`, `driver_number`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `meeting_key` | Int64 | Evento | `starting_grid.meeting_key` |
| `session_key` | Int64 | Sessão de classificação que define o grid (não a da corrida) | `starting_grid.session_key` |
| `driver_number` | Int64 | Número do carro | `starting_grid.driver_number` |
| `position` | Int64 | Posição no grid | `starting_grid.position` |
| `lap_duration` | Float64 | Volta da classificação (s) | `starting_grid.lap_duration` |

## `weather`

Clima na pista, a cada minuto. Partição: `weather/year=<ano>/session_key=<k>.parquet`. Chave natural: `session_key`, `date`.

| Coluna | Tipo | Descrição | Origem |
|---|---|---|---|
| `meeting_key` | Int64 | Evento | `weather.meeting_key` |
| `session_key` | Int64 | Sessão | `weather.session_key` |
| `date` | Datetime(UTC) | Momento da medição | `weather.date` |
| `air_temperature` | Float64 | Temperatura do ar (°C) | `weather.air_temperature` |
| `track_temperature` | Float64 | Temperatura da pista (°C) | `weather.track_temperature` |
| `humidity` | Float64 | Umidade (%) | `weather.humidity` |
| `pressure` | Float64 | Pressão (mbar) | `weather.pressure` |
| `rainfall` | Boolean | Se está chovendo (a API envia `0`/`1`) | `weather.rainfall` |
| `wind_speed` | Float64 | Velocidade do vento (m/s) | `weather.wind_speed` |
| `wind_direction` | Int64 | Direção do vento (0–359°) | `weather.wind_direction` |
