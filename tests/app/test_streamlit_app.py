"""Testes de interface com `AppTest`, sobre o data lake mínimo da fixture `lake`."""

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

import f1

ENTRYPOINT = Path(f1.__file__).parent / "streamlit_app.py"


@pytest.fixture
def app(lake, monkeypatch) -> AppTest:
    monkeypatch.setenv("F1_DATA_DIR", str(lake))
    st.cache_data.clear()
    return AppTest.from_file(str(ENTRYPOINT), default_timeout=60).run()


def open_page(app: AppTest, name: str) -> AppTest:
    app.switch_page(f"app_pages/{name}.py").run()
    assert not app.exception
    return app


def metrics(app: AppTest) -> dict[str, str]:
    return {m.label: m.value for m in app.metric}


def test_last_race_is_default_page(app):
    assert not app.exception
    assert app.title[0].value == "Última corrida"
    assert app.subheader[0].value == "Miami Grand Prix 2024"
    assert metrics(app)["Vencedor"] == "NOR"


def test_last_race_follows_meeting_filter_and_shows_grid(app):
    app.selectbox(key="filter_meeting").set_value(1).run()

    assert not app.exception
    assert metrics(app)["Vencedor"] == "VER"
    assert app.dataframe[0].value["Grid"].to_list() == [2, 1]


def test_season_toggle_changes_points(app):
    open_page(app, "temporada")
    assert len(app.metric) == 4
    assert metrics(app)["Corridas com resultado"] == "2 de 2"
    # Corridas: VER 25+18, NOR 18+25 e 2 pontos de volta rápida. Sprint: VER 8, NOR 7.
    assert app.metric[0].delta == "52 pontos"

    app.toggle(key="include_sprints").set_value(False).run()

    assert not app.exception
    assert app.metric[0].delta == "45 pontos"


def test_season_lists_winners_of_selected_session_type(app):
    open_page(app, "temporada")
    assert app.dataframe[0].value["Vencedor"].to_list() == ["Max VERSTAPPEN", "Lando NORRIS"]

    app.selectbox(key="filter_session").set_value("Qualifying").run()

    assert not app.exception
    assert app.dataframe[0].value["Pole"].to_list() == ["Max VERSTAPPEN"]


def test_filters_persist_across_pages_and_reset_invalid_meeting(app):
    app.selectbox(key="filter_meeting").set_value(1).run()
    open_page(app, "voltas")
    assert app.selectbox(key="filter_meeting").value == 1
    assert app.multiselect[0].value == [1, 4]

    # O GP 1 não tem sprint: o filtro volta para "Todos".
    app.selectbox(key="filter_session").set_value("Sprint").run()

    assert not app.exception
    assert app.selectbox(key="filter_meeting").value == 0


def test_laps_slider_limits_rows_per_circuit(app):
    open_page(app, "voltas")
    app.slider(key="laps_limit").set_value(1).run()

    assert app.dataframe[0].value["Tempo (s)"].to_list() == [82.0, 82.0]


def test_data_lake_page(app):
    open_page(app, "data_lake")
    assert metrics(app)["Tabelas"] == "7"

    app.selectbox(key="lake_table").set_value("pit").run()

    assert not app.exception
    assert app.info[0].value == "Sem linhas para estes filtros."


def test_empty_lake_shows_instructions(tmp_path, monkeypatch):
    monkeypatch.setenv("F1_DATA_DIR", str(tmp_path))
    st.cache_data.clear()
    app = AppTest.from_file(str(ENTRYPOINT), default_timeout=60).run()

    assert not app.exception
    assert "poetry run python -m f1" in app.info[0].value
