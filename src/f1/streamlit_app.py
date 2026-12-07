"""Painel de Fórmula 1 em Streamlit, sobre os Parquet gerados pelo pipeline.

Uso (a partir da raiz do projeto, para carregar o tema de `.streamlit/config.toml`):
`poetry run streamlit run src/f1/streamlit_app.py`
"""

import streamlit as st

from f1.app import queries
from f1.app.filters import render_sidebar
from f1.exceptions import F1Error


def main() -> None:
    """Monta a navegação e os filtros globais e executa a página escolhida."""
    st.set_page_config(page_icon=":material/sports_motorsports:", layout="wide")
    page = st.navigation(
        [
            st.Page(
                "app_pages/ultima_corrida.py",
                title="Última corrida",
                icon=":material/sports_score:",
                help="Resultado, pneus e clima da sessão mais recente ou do GP escolhido.",
                default=True,
            ),
            st.Page(
                "app_pages/temporada.py",
                title="Temporada",
                icon=":material/trophy:",
                help="Pontos por piloto e vencedores de cada corrida da temporada.",
            ),
            st.Page(
                "app_pages/voltas.py",
                title="Voltas",
                icon=":material/timer:",
                help="Voltas mais rápidas por circuito e ritmo volta a volta de um GP.",
            ),
            st.Page(
                "app_pages/data_lake.py",
                title="Data Lake",
                icon=":material/database:",
                help="Volume, atualização e amostra das tabelas Parquet do projeto.",
            ),
        ]
    )
    st.title(page.title, anchor=False)

    data_dir = queries.data_dir()
    try:
        years = queries.load_years(data_dir)
        if not years:
            st.info(
                f"Nenhum resultado em `{data_dir}`. Rode antes: `poetry run python -m f1`.",
                title="Data lake vazio",
            )
            return
        render_sidebar(years)
        page.run()
    except F1Error as exc:
        st.error(str(exc), title="Não foi possível ler os dados")


if __name__ == "__main__":
    main()
