"""Figuras do painel. A conversão para float ocorre apenas no desenho."""

import plotly.graph_objects as go

from src import metricas
from src.formatos import mes_ano, moeda

VERDE = "#078779"
AZUL = "#4364bf"


def _estilo(fig: go.Figure) -> go.Figure:
    fig.update_layout(
        template="none",
        height=258,
        showlegend=False,
        dragmode=False,
        paper_bgcolor="white",
        plot_bgcolor="white",
        separators=",.",
        font={"family": "Arial, sans-serif", "size": 12, "color": "#56697c"},
        hoverlabel={"bgcolor": "#163247", "font_color": "white", "bordercolor": "#163247"},
    )
    fig.update_xaxes(fixedrange=True, showline=False, zeroline=False, ticks="")
    fig.update_yaxes(fixedrange=True, showline=False, zeroline=False, ticks="")
    return fig


def grafico_mensal(df) -> go.Figure:
    serie = metricas.receita_mensal(df)
    meses = [mes_ano(mes) for mes in serie.index]
    rotulos = [mes[:3] for mes in meses] if df.data.dt.year.nunique() == 1 else meses
    fig = go.Figure(
        go.Scatter(
            x=meses,
            y=[float(v) for v in serie],
            mode="lines+markers",
            line={"color": VERDE, "width": 3},
            marker={"size": 8, "color": "white", "line": {"width": 2.5, "color": VERDE}},
            fill="tozeroy",
            fillgradient={
                "type": "vertical",
                "colorscale": [[0, "rgba(7,135,121,0.01)"], [1, "rgba(7,135,121,0.23)"]],
            },
            customdata=[moeda(v) for v in serie],
            hovertemplate="<b>%{x}</b><br>%{customdata}<extra></extra>",
        )
    )
    fig.update_layout(margin={"l": 8, "r": 10, "t": 12, "b": 12}, hovermode="x")
    fig.update_xaxes(
        type="category",
        tickvals=meses,
        ticktext=rotulos,
        showgrid=False,
        automargin=True,
        range=[-0.3, len(meses) - 0.7],
        ticklabelstandoff=9,
    )
    fig.update_yaxes(
        tickprefix="R$ ",
        tickformat=",.0f",
        gridcolor="#e9eef2",
        griddash="dot",
        rangemode="tozero",
        nticks=6,
        automargin=True,
        ticklabelstandoff=10,
    )
    return _estilo(fig)


def grafico_cidades(df) -> go.Figure:
    ranking = metricas.cinco_cidades(df)
    valores = [float(v) for v in ranking]
    fig = go.Figure(
        go.Bar(
            y=ranking.index.tolist(),
            x=valores,
            orientation="h",
            width=0.53,
            marker={"color": AZUL, "cornerradius": 5},
            text=[moeda(v) for v in ranking],
            textposition="outside",
            cliponaxis=False,
            textfont={"size": 12, "color": "#263f5a"},
            constraintext="none",
            hovertemplate="<b>%{y}</b><br>%{text}<extra></extra>",
        )
    )
    fig.update_layout(margin={"l": 4, "r": 95, "t": 2, "b": 2})
    fig.update_yaxes(autorange="reversed", automargin=True, showgrid=False, ticksuffix="   ")
    fig.update_xaxes(visible=False, range=[0, max(valores, default=0) or 1])
    return _estilo(fig)
