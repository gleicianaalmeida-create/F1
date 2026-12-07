# F1: pipeline de dados OpenF1

Pipeline ETL em Python que extrai dados históricos de Fórmula 1 da
[OpenF1](https://openf1.org/docs/), normaliza os dados e grava em Parquet particionado,
com uma camada DuckDB para análise.

!!! note "Fonte dos dados"
    A OpenF1 é um projeto **não oficial**, sem ligação com as empresas da Fórmula 1.
    Os dados históricos cobrem **2023 em diante** e não exigem autenticação.

## O que o pipeline faz

1. Busca os eventos (`meetings`) de um ano e as sessões (`sessions`) de cada evento.
2. Para cada sessão, busca os endpoints do MVP: `drivers`, `laps`, `pit`, `stints`,
   `session_result`, `starting_grid` e `weather`.
3. Converte os registros para tipos explícitos, normaliza campos especiais e remove duplicatas.
4. Grava um arquivo Parquet por sessão (ou por evento) em `data/<endpoint>/year=<ano>/`.
5. Cria ou atualiza uma view por endpoint no DuckDB (`data/f1.duckdb`).

Reprocessar o mesmo ano ou evento substitui as partições, sem duplicar dados.

## Por onde começar

- [Setup](setup.md): instalação com Poetry e variáveis de ambiente.
- [Executando os pipelines](guias/executando-pipelines.md): comandos e exemplos de consulta.
- [Dashboard Streamlit](guias/dashboard.md): páginas, filtros e cálculo dos pontos.
- [Arquitetura](arquitetura.md): camadas, fluxo e decisões.
- [Dicionário de dados](dicionario-de-dados.md): tabelas, colunas e tipos.
- [Referência do código](referencia.md): documentação gerada a partir das docstrings.

## Fora do escopo do MVP

`car_data` e `location` (telemetria de alto volume), `position`, `intervals`, `overtakes`,
`race_control`, campeonatos, `team_radio` e dados em tempo real (exigem assinatura paga).
