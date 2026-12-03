# OpenF1 API: resumo da documentação

> Fonte: <https://openf1.org/docs/>. A OpenF1 é um projeto **não oficial** e não tem ligação com as empresas da Fórmula 1.

---

## 1. Visão geral

| Item | Detalhe |
|---|---|
| **URL base** | `https://api.openf1.org/v1/<endpoint>` |
| **Dados históricos** | De **2023 em diante**, gratuitos e **sem autenticação** |
| **Dados em tempo real** | Exigem **assinatura paga** (veja o tutorial *Streaming live data* em <https://openf1.org/auth.html>) |
| **Formato** | JSON por padrão. Para CSV, adicione `csv=true` |
| **Método** | `GET` |

```text
https://api.openf1.org/v1/sessions?year=2023&csv=true
```

---

## 2. Filtros e consultas

- Os filtros são parâmetros na URL. **Todo atributo pode ser filtrado, exceto os do tipo array.**
- Operadores de comparação: `=`, `>`, `<`, `>=`, `<=`. Em alguns clientes HTTP é preciso codificá-los na URL, por exemplo `<` vira `%3C`.
- Para filtrar por **vários valores**, repita o parâmetro: `driver_number=4&driver_number=81`.
- **Datas** aceitam os formatos do `dateutil.parser.parse` do Python, por exemplo:
  - `2021-09-10`
  - `2021-09-10T14:30:20+00:00`
  - `09/10/2021`
- A palavra-chave **`latest`** em `meeting_key` ou `session_key` devolve o evento ou a sessão **mais recente ou em andamento**.

```text
# Intervalo de datas
https://api.openf1.org/v1/race_control?date>=2023-01-01&date<2023-09-01

# Janela de tempo dentro de uma sessão
https://api.openf1.org/v1/location?session_key=9161&driver_number=81&date>2023-09-16T13:03:35.200&date<2023-09-16T13:03:35.800

# Sessão mais recente
https://api.openf1.org/v1/drivers?session_key=latest
```

---

## 3. Chaves principais (relacionamento)

```text
meeting (meeting_key)       → fim de semana de GP ou de testes
 └─ session (session_key)   → Treino, Classificação, Sprint, Corrida...
     └─ dados por piloto (driver_number) → car_data, laps, pit, position, ...
```

- `meeting_key`: identificador do evento (GP).
- `session_key`: identificador da sessão.
- `driver_number`: número do carro do piloto.
- `date`: horário UTC no formato ISO 8601. Está presente na maioria dos endpoints.

---

## 4. Tabela-resumo dos endpoints

| Endpoint | O que traz | Frequência / observação |
|---|---|---|
| `car_data` | Telemetria do carro (velocidade, RPM, marcha, acelerador, freio, DRS) | ~3,7 Hz |
| `championship_drivers` | Classificação do campeonato de pilotos | **Beta**, só em corridas |
| `championship_teams` | Classificação do campeonato de construtores | **Beta**, só em corridas |
| `drivers` | Dados dos pilotos em uma sessão | por sessão |
| `intervals` | Diferença para o líder e para o carro da frente | só em corridas, ~4 s |
| `laps` | Dados volta a volta (setores, velocidades) | por volta |
| `location` | Posição x/y/z do carro na pista | ~3,7 Hz |
| `meetings` | Eventos (GPs e testes) | atualizado todo dia à meia-noite UTC |
| `overtakes` | Ultrapassagens / trocas de posição | só em corridas, pode estar incompleto |
| `pit` | Passagens pelo pit lane | por pit stop |
| `position` | Posição dos pilotos ao longo da sessão | a cada mudança |
| `race_control` | Bandeiras, safety car, incidentes, status da sessão | por evento |
| `sessions` | Sessões (treino, classificação, corrida...) | atualizado todo dia à meia-noite UTC |
| `session_result` | Resultado final da sessão | minutos após o resultado oficial |
| `starting_grid` | Grid de largada | minutos após o resultado oficial |
| `stints` | Stints e compostos de pneu | por stint |
| `team_radio` | Áudios de rádio piloto/equipe | seleção parcial, pouca cobertura em 2026 |
| `weather` | Clima na pista | a cada minuto |

---

## 5. Endpoints em detalhe

### 5.1 `car_data`: telemetria
| Campo | Descrição |
|---|---|
| `speed` | Velocidade (km/h) |
| `rpm` | Rotações do motor |
| `n_gear` | Marcha (1–8; 0 = neutro) |
| `throttle` | % do acelerador |
| `brake` | 100 = pressionado, 0 = solto |
| `drs` | Status do DRS (veja a tabela abaixo) |
| `date`, `driver_number`, `session_key`, `meeting_key` | Chaves |

**Valores do DRS:** `0`, `1` = desligado · `8` = detectado, habilitado ao entrar na zona · `10`, `12`, `14` = ligado · `2`, `3`, `9` = desconhecido.

```text
https://api.openf1.org/v1/car_data?driver_number=55&session_key=9159&speed>=315
```

### 5.2 `championship_drivers` (beta)
Campos: `driver_number`, `points_start` / `points_current` (pontos antes e durante/depois da corrida), `position_start` / `position_current`, `session_key`, `meeting_key`.
```text
https://api.openf1.org/v1/championship_drivers?session_key=9839&driver_number=4&driver_number=81
```

### 5.3 `championship_teams` (beta)
Campos: `team_name`, `points_start` / `points_current`, `position_start` / `position_current`, `session_key`, `meeting_key`.
```text
https://api.openf1.org/v1/championship_teams?session_key=9839&team_name=McLaren
```

### 5.4 `drivers`
| Campo | Descrição |
|---|---|
| `driver_number` | Número do carro |
| `first_name`, `last_name`, `full_name` | Nome |
| `broadcast_name` | Nome como aparece na TV |
| `name_acronym` | Sigla de 3 letras (ex.: VER) |
| `team_name`, `team_colour` | Equipe e cor (hex `RRGGBB`) |
| `headshot_url` | Foto do piloto |
| `country_code` | **Descontinuado**, será removido no fim de 2026 |

```text
https://api.openf1.org/v1/drivers?driver_number=1&session_key=9158
```

### 5.5 `intervals` (só em corridas, ~4 s)
- `gap_to_leader`: diferença para o líder em segundos. Vale `+1 LAP` se o piloto levou volta e `null` para o líder.
- `interval`: diferença para o carro da frente, com as mesmas convenções.
```text
https://api.openf1.org/v1/intervals?session_key=9165&interval>0&interval<0.005
```

### 5.6 `laps`
| Campo | Descrição |
|---|---|
| `lap_number` | Número da volta (começa em 1) |
| `lap_duration` | Tempo da volta (s) |
| `duration_sector_1/2/3` | Tempo de cada setor (s) |
| `segments_sector_1/2/3` | Cores dos mini-setores (códigos) |
| `i1_speed`, `i2_speed` | Velocidade nos pontos intermediários (km/h) |
| `st_speed` | Velocidade no speed trap (km/h) |
| `is_pit_out_lap` | Volta de saída do pit |
| `date_start` | Início aproximado da volta |

**Códigos dos segmentos:** `0` = sem dado · `2048` = amarelo · `2049` = verde · `2051` = roxo · `2064` = pit lane · `2050`, `2052`, `2068` = desconhecido.
⚠️ Os segmentos **não vêm preenchidos em corridas**.
```text
https://api.openf1.org/v1/laps?session_key=9161&driver_number=63&lap_number=8
```

### 5.7 `location` (~3,7 Hz)
Campos: `x`, `y`, `z` (coordenadas 3D). A origem (0,0,0) é arbitrária e não há precisão lateral, então os dados servem para ver o progresso do carro ao longo da pista.
```text
https://api.openf1.org/v1/location?session_key=9161&driver_number=81&date>2023-09-16T13:03:35.200&date<2023-09-16T13:03:35.800
```

### 5.8 `meetings`
Campos principais: `meeting_key`, `meeting_name`, `meeting_official_name`, `year`, `date_start`, `date_end`, `gmt_offset`, `is_cancelled`, `location`, `country_name` / `country_code` / `country_key` / `country_flag`, `circuit_key`, `circuit_short_name`, `circuit_type` (`Permanent`, `Temporary - Street`, `Temporary - Road`), `circuit_image`, `circuit_info_url`.
```text
https://api.openf1.org/v1/meetings?year=2026&country_name=Singapore
```

### 5.9 `overtakes` (só em corridas)
Inclui ultrapassagens na pista e trocas de posição por pit stop ou punição.
Campos: `overtaking_driver_number`, `overtaken_driver_number`, `position` (nova posição de quem ultrapassou), `date`.
```text
https://api.openf1.org/v1/overtakes?session_key=9636&overtaking_driver_number=63&overtaken_driver_number=4&position=1
```

### 5.10 `pit`
| Campo | Descrição |
|---|---|
| `lap_number` | Volta do pit stop |
| `lane_duration` | Tempo total no pit lane (s) |
| `stop_duration` | Tempo com o carro parado (s). Existe a partir do **GP dos EUA de 2024**. Desde 2026 pode só aparecer horas depois da sessão |
| `pit_duration` | **Descontinuado** (igual a `lane_duration`), será removido no fim de 2026 |

```text
https://api.openf1.org/v1/pit?session_key=9877&stop_duration<2.3
```

### 5.11 `position`
Campos: `position` (começa em 1), `driver_number`, `date`. Traz a posição inicial e cada mudança depois dela.
```text
https://api.openf1.org/v1/position?meeting_key=1217&driver_number=40&position<=3
```

### 5.12 `race_control`
| Campo | Descrição |
|---|---|
| `category` | `SessionStatus`, `CarEvent`, `Drs`, `Flag`, `SafetyCar`... |
| `flag` | `GREEN`, `YELLOW`, `DOUBLE YELLOW`, `CHEQUERED`, `BLACK AND WHITE`... |
| `scope` | `Track`, `Driver`, `Sector` |
| `sector` | Mini-setor do evento |
| `message` | Descrição do evento |
| `lap_number` | Volta (em corridas) |
| `qualifying_phase` | 1, 2 ou 3 (classificação) |

```text
https://api.openf1.org/v1/race_control?flag=BLACK AND WHITE&driver_number=1&date>=2023-01-01&date<2023-09-01
```

### 5.13 `sessions`
Campos principais: `session_key`, `session_name` (`Practice 1`, `Qualifying`, `Race`...), `session_type` (`Practice`, `Qualifying`, `Race`), `date_start`, `date_end`, `gmt_offset`, `is_cancelled`, `year`, `meeting_key`, mais dados do circuito e do país.
```text
https://api.openf1.org/v1/sessions?country_name=Belgium&session_name=Sprint%20Qualifying&year=2023
```

### 5.14 `session_result`
| Campo | Descrição |
|---|---|
| `position` | Posição final |
| `duration` | Melhor volta (treino/classificação) ou tempo total (corrida). Na classificação é um array `[Q1, Q2, Q3]` |
| `gap_to_leader` | Diferença em segundos ou `+N LAP(S)`. Na classificação é um array `[Q1, Q2, Q3]` |
| `number_of_laps` | Voltas completadas |
| `dnf`, `dns`, `dsq` | Não terminou / não largou / desclassificado |

```text
https://api.openf1.org/v1/session_result?session_key=7782&position%3C=3
```

### 5.15 `starting_grid`
Campos: `position` (posição no grid), `lap_duration` (volta da classificação), `driver_number`.
```text
https://api.openf1.org/v1/starting_grid?session_key=7783&position%3C=3
```

### 5.16 `stints`
| Campo | Descrição |
|---|---|
| `stint_number` | Número do stint (começa em 1) |
| `compound` | Pneu: `SOFT`, `MEDIUM`, `HARD`... |
| `lap_start`, `lap_end` | Primeira e última volta do stint |
| `tyre_age_at_start` | Idade do pneu (voltas) no início do stint |

```text
https://api.openf1.org/v1/stints?session_key=9165&tyre_age_at_start>=3
```

### 5.17 `team_radio`
Campos: `recording_url` (link do áudio), `driver_number`, `date`.
⚠️ Traz só uma seleção dos rádios, não o registro completo. A F1 não libera rádios de todas as sessões, e **desde 2026 a maioria dos eventos não tem nenhum**.
```text
https://api.openf1.org/v1/team_radio?session_key=9158&driver_number=11
```

### 5.18 `weather` (a cada minuto)
| Campo | Descrição |
|---|---|
| `air_temperature` / `track_temperature` | Temperatura do ar e da pista (°C) |
| `humidity` | Umidade (%) |
| `pressure` | Pressão (mbar) |
| `rainfall` | Se está chovendo |
| `wind_speed` | Vento (m/s) |
| `wind_direction` | Direção do vento (0–359°) |

```text
https://api.openf1.org/v1/weather?meeting_key=1208&wind_direction>=130&track_temperature>=52
```

---

## 6. Limitações e pontos de atenção

- Os dados históricos só cobrem **2023 em diante**.
- Campos **descontinuados**, que saem no fim de 2026: `drivers.country_code` e `pit.pit_duration`.
- `pit.stop_duration` só existe a partir do GP dos EUA de 2024.
- `intervals`, `overtakes` e os campeonatos só têm dados de **corridas**.
- Os segmentos de mini-setor em `laps` não vêm preenchidos em corridas e podem não bater com as cores mostradas na TV.
- `overtakes` pode estar incompleto.
- A cobertura de `team_radio` caiu muito em 2026. É uma limitação da própria F1.
- A documentação não informa limites de taxa (rate limit) nem detalhes de autenticação do tempo real.

---

## 7. Links úteis

- Documentação: <https://openf1.org/docs/>
- Tempo real / autenticação: <https://openf1.org/auth.html>
- Código-fonte: <https://github.com/br-g/openf1>
- Dúvidas: <https://github.com/br-g/openf1/discussions>
- Bugs: <https://github.com/br-g/openf1/issues>
