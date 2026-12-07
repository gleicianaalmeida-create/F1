# Dashboard Streamlit

Painel multipágina, em tema escuro, sobre os Parquet gerados pelo pipeline. Ele não chama a
API: para atualizar os números, [execute o pipeline](executando-pipelines.md).

```bash
poetry run streamlit run src/f1/streamlit_app.py
```

Execute a partir da raiz do projeto, para o Streamlit carregar o tema de
`.streamlit/config.toml`. Os dados vêm de `F1_DATA_DIR` (padrão: `data`).

## Páginas

| Página | Conteúdo |
|---|---|
| Última corrida | Resultado, grid, pneus, volta mais rápida e clima da sessão mais recente |
| Temporada | Pontos por piloto, líderes e vencedores; selecionar uma linha abre o resultado |
| Voltas | Voltas mais rápidas por circuito e, com um GP escolhido, o ritmo volta a volta |
| Data Lake | Linhas, arquivos, tamanho e amostra de cada tabela |

## Filtros globais

Ficam na barra lateral e valem para todas as páginas.

| Filtro | Efeito |
|---|---|
| Temporada | Ano dos dados |
| Tipo de sessão | Corrida, sprint ou classificação. Em Temporada, muda só a lista de vencedores |
| Grande Prêmio | Restringe a página ao GP. Em Temporada, mostra o campeonato **até** aquele GP |

O filtro de GP só lista eventos que já têm resultado gravado.

## Como os pontos são calculados

A OpenF1 não entrega pontos em `session_result`, então `f1.transform.standings` os calcula
pela posição final:

- corrida: 25, 18, 15, 12, 10, 8, 6, 4, 2 e 1 para os dez primeiros;
- sprint: 8 a 1 para os oito primeiros;
- volta mais rápida: 1 ponto para quem terminou no top 10, até 2024.

Empates são decididos por vitórias, segundos e terceiros lugares. Corridas com pontuação
reduzida e pontos retirados por punição não são tratados.

## Cache

As consultas ficam em cache por 10 minutos. Para ver uma carga nova antes disso, use
**Clear cache** no menu do app. As consultas rodam em um DuckDB em memória, então o dashboard
pode ficar aberto enquanto o pipeline atualiza `f1.duckdb`.
