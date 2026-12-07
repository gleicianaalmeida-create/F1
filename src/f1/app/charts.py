"""Figuras Plotly do app; fundo, fontes e grade vêm do tema escuro do Streamlit."""

import plotly.graph_objects as go
import polars as pl

from f1.utils.formatting import fmt_laptime

CHART_CONFIG = {"displayModeBar": False}
BACKGROUND = "#171614"
"""Fundo do tema escuro do Streamlit, usado para separar barras vizinhas."""
FALLBACK_COLOR = "#9aa0a6"
SLOW_LAP_FACTOR = 1.07
"""Voltas acima de 107% da melhor (safety car, por exemplo) saem do gráfico de ritmo."""
COMPOUNDS = {
    "SOFT": ("Macio", "#ec4647"),
    "MEDIUM": ("Médio", "#f2c200"),
    "HARD": ("Duro", "#e8e8e8"),
    "INTERMEDIATE": ("Intermediário", "#2fa84f"),
    "WET": ("Chuva", "#257de0"),
}
"""Nome e cor de cada composto, seguindo a convenção da F1."""
UNKNOWN_COMPOUND = ("Desconhecido", "#6b7280")
_TOP_LEGEND = {"orientation": "h", "yanchor": "bottom", "y": 1, "x": 0, "title": None}


def team_color(colour: str | None) -> str:
    """Converte o `team_colour` da API (hexadecimal sem `#`) em cor CSS."""
    return f"#{colour}" if colour else FALLBACK_COLOR


def points_figure(standings: pl.DataFrame) -> go.Figure:
    """Barras horizontais de pontos por piloto, na cor da equipe.

    O nome da equipe também vai no rótulo do eixo, porque algumas equipes têm cores
    quase iguais (Ferrari e Audi, por exemplo).

    Args:
        standings: Saída de `driver_standings`.

    Returns:
        Figura com o líder no topo.
    """
    labels = [
        f"{acronym} · {team}"
        for acronym, team in standings.select("name_acronym", "team_name").iter_rows()
    ]
    fig = go.Figure(
        go.Bar(
            x=standings["points"].to_list(),
            y=labels,
            orientation="h",
            marker={
                "color": [team_color(c) for c in standings["team_colour"].to_list()],
                "cornerradius": 4,
            },
            text=standings["points"].to_list(),
            textposition="outside",
            cliponaxis=False,
            customdata=standings.select("full_name", "team_name", "wins").rows(),
            hovertemplate=(
                "<b>%{customdata[0]}</b><br>%{customdata[1]}<br>"
                "Pontos: %{x}<br>Vitórias: %{customdata[2]}<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        height=70 + 26 * standings.height,
        margin={"l": 0, "r": 36, "t": 8, "b": 40},
        bargap=0.3,
        showlegend=False,
    )
    fig.update_xaxes(title="Pontos", rangemode="tozero")
    fig.update_yaxes(autorange="reversed", showgrid=False, automargin=True, title=None)
    return fig


def tyre_figure(stints: pl.DataFrame, results: pl.DataFrame) -> go.Figure:
    """Estratégia de pneus: uma barra por stint, com os pilotos na ordem do resultado.

    Args:
        stints: Stints da sessão.
        results: Resultado da sessão, já ordenado.

    Returns:
        Figura com uma série por composto.
    """
    data = stints.join(results.select("driver_number", "name_acronym"), on="driver_number")
    known = list(COMPOUNDS)
    groups = [(data.filter(pl.col("compound") == c), COMPOUNDS[c]) for c in known]
    groups.append((data.filter(~pl.col("compound").is_in(known)), UNKNOWN_COMPOUND))

    fig = go.Figure()
    for group, (label, color) in groups:
        if group.is_empty():
            continue
        fig.add_bar(
            y=group["name_acronym"].to_list(),
            x=(group["lap_end"] - group["lap_start"] + 1).to_list(),
            base=(group["lap_start"] - 1).to_list(),
            orientation="h",
            name=label,
            marker={
                "color": color,
                "line": {"color": BACKGROUND, "width": 2},
                "cornerradius": 4,
            },
            customdata=group.select("lap_start", "lap_end").rows(),
            hovertemplate=(
                f"<b>%{{y}}</b> · {label}<br>Voltas %{{customdata[0]}} a %{{customdata[1]}}"
                "<extra></extra>"
            ),
        )
    fig.update_layout(
        height=90 + 33 * results.height,
        barmode="overlay",
        bargap=0.3,
        margin={"l": 0, "r": 8, "t": 36, "b": 40},
        legend=_TOP_LEGEND,
        showlegend=True,
    )
    fig.update_xaxes(title="Volta", rangemode="tozero")
    fig.update_yaxes(
        categoryorder="array",
        categoryarray=results["name_acronym"].to_list(),
        autorange="reversed",
        showgrid=False,
        automargin=True,
        title=None,
    )
    return fig


def pace_figure(laps: pl.DataFrame, drivers: pl.DataFrame) -> go.Figure:
    """Tempo de cada volta, uma linha por piloto.

    Voltas de saída do box e acima de 107% da melhor viram lacunas. Companheiros de
    equipe têm a mesma cor, então o segundo usa linha tracejada.

    Args:
        laps: Voltas cronometradas da sessão (não vazio).
        drivers: Pilotos a mostrar (linhas do resultado da sessão).

    Returns:
        Figura de linhas.
    """
    limit = laps["lap_duration"].min() * SLOW_LAP_FACTOR
    laps = laps.filter(~pl.col("is_pit_out_lap") & (pl.col("lap_duration") <= limit))
    fig = go.Figure()
    seen_teams: set[str] = set()
    for driver in drivers.iter_rows(named=True):
        own = laps.filter(pl.col("driver_number") == driver["driver_number"])
        if own.is_empty():
            continue
        times = dict(own.select("lap_number", "lap_duration").iter_rows())
        x = list(range(min(times), max(times) + 1))
        y = [times.get(lap) for lap in x]
        fig.add_scatter(
            x=x,
            y=y,
            name=driver["name_acronym"],
            mode="lines+markers",
            connectgaps=False,
            line={
                "color": team_color(driver["team_colour"]),
                "width": 2,
                "dash": "dash" if driver["team_name"] in seen_teams else "solid",
            },
            marker={"size": 5},
            customdata=[fmt_laptime(value) for value in y],
            hovertemplate="%{customdata}",
        )
        seen_teams.add(driver["team_name"])
    fig.update_layout(
        height=420,
        hovermode="x unified",
        margin={"l": 0, "r": 8, "t": 36, "b": 40},
        legend=_TOP_LEGEND,
        showlegend=True,
    )
    fig.update_xaxes(title="Volta")
    fig.update_yaxes(title="Tempo (s)")
    return fig
