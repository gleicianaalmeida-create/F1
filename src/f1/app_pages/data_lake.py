"""Página "Data Lake": inventário e amostra dos Parquet do projeto."""

import polars as pl
import streamlit as st

from f1.app import queries
from f1.app.filters import current_filters
from f1.config.endpoints import ENDPOINTS

MEGABYTE = 1_000_000

filters = current_filters()
data_dir = queries.data_dir()
inventory = queries.load_inventory(data_dir)

st.caption("Inventário de todas as temporadas · a amostra segue os filtros de temporada e GP")
size_mb = inventory["size_bytes"].sum() / MEGABYTE
cards = (
    ("Tabelas", inventory["table"].n_unique(), None),
    ("Arquivos Parquet", inventory["files"].sum(), "localized"),
    ("Linhas", inventory["rows"].sum(), "localized"),
    ("Tamanho", f"{size_mb:.1f} MB", None),
)
for column, (label, value, number_format) in zip(st.columns(4), cards, strict=True):
    column.metric(label, value, format=number_format, border=True)

with st.container(border=True):
    st.markdown("**Linhas por tabela e temporada**")
    by_year = inventory.sort("year").pivot(on="year", index="table", values="rows")
    totals = inventory.group_by("table").agg(
        pl.col("files").sum().alias("Arquivos"),
        (pl.col("size_bytes").sum() / MEGABYTE).alias("Tamanho (MB)"),
        pl.col("updated_at").max().alias("Última gravação (UTC)"),
    )
    st.dataframe(
        by_year.join(totals, on="table", maintain_order="left").rename({"table": "Tabela"}),
        hide_index=True,
        column_config={
            "Tamanho (MB)": st.column_config.NumberColumn(format="%.2f"),
            "Última gravação (UTC)": st.column_config.DatetimeColumn(
                format="DD/MM/YYYY HH:mm", timezone="UTC"
            ),
        },
        alt="Linhas por temporada, arquivos e tamanho de cada tabela",
    )

with st.container(border=True):
    st.markdown("**Amostra**")
    table = st.selectbox("Tabela", list(ENDPOINTS), key="lake_table", persist_state="session")
    preview = queries.load_preview(data_dir, table, filters.year, filters.meeting_key)
    if preview.is_empty():
        st.info("Sem linhas para estes filtros.")
    else:
        st.caption(f"{preview.width} colunas · até {queries.PREVIEW_ROWS} linhas")
        st.dataframe(preview, hide_index=True, height=380, alt=f"Amostra da tabela {table}")
