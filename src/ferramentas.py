"""Ferramentas de leitura. O modelo só pode escolher nomes deste catálogo."""

import json
from datetime import date

import pandas as pd

from src import metricas as m
from src.formatos import mes_ano, moeda, percentual


def resumo_vendas(df: pd.DataFrame) -> list[str]:
    if df.empty:
        return ["Nenhum pedido corresponde aos filtros."]
    r = m.resumo(df)
    return [
        f"A receita dos pedidos concluídos foi de {moeda(r['receita'])}.",
        f"Dos {r['pedidos']} pedidos, {r['concluidos']} foram concluídos e {r['cancelados']} foram cancelados.",
        f"O ticket médio foi de {moeda(r['ticket'])} por pedido concluído.",
        f"Foram vendidas {r['unidades']} unidades a {r['clientes']} clientes únicos.",
        f"A receita média por cliente foi de {moeda(r['por_cliente'])}.",
        f"A taxa de cancelamento foi de {percentual(r['taxa'])}.",
    ]


def receita_mensal(df: pd.DataFrame) -> list[str]:
    serie = m.receita_mensal(df)
    if serie.empty:
        return ["Não houve vendas concluídas neste recorte."]
    return [
        f"Em {mes_ano(mes)}, a receita foi de {moeda(valor)}." for mes, valor in serie.items()
    ] + [
        f"O maior faturamento mensal foi em {mes_ano(serie.idxmax())}, com {moeda(serie.max())}.",
        f"O menor faturamento entre os meses com vendas foi em {mes_ano(serie.idxmin())}, com {moeda(serie.min())}.",
    ]


def cancelamentos(df: pd.DataFrame) -> list[str]:
    return [
        (
            f"Foram cancelados {m.pedidos_cancelados(df)} de {m.pedidos_totais(df)} pedidos. "
            f"A taxa de cancelamento foi de {percentual(m.taxa_cancelamento(df))}."
        )
    ]


def media_por_cliente(df: pd.DataFrame) -> list[str]:
    return [
        (
            f"A receita média por cliente foi de {moeda(m.receita_media_por_cliente(df))}, "
            f"considerando {m.clientes_unicos(df)} compradores distintos com pedidos concluídos."
        )
    ]


def principais_cidades(df: pd.DataFrame) -> list[str]:
    ranking = m.cinco_cidades(df)
    return [
        f"{posicao}º lugar em receita — {cidade} com {moeda(valor)}."
        for posicao, (cidade, valor) in enumerate(ranking.items(), start=1)
    ] or ["Não houve vendas concluídas neste recorte."]


def vendas_por_periodo(df: pd.DataFrame, inicio: str, fim: str) -> list[str]:
    try:
        de, ate = date.fromisoformat(inicio), date.fromisoformat(fim)
        if (de.isoformat(), ate.isoformat()) != (inicio, fim):
            raise ValueError
    except (TypeError, ValueError):
        raise ValueError("Use datas válidas no formato AAAA-MM-DD.") from None
    if de > ate:
        raise ValueError("A data inicial não pode ser posterior à final.")
    # A seleção do modelo só pode restringir os filtros atuais da interface.
    recorte = df.loc[df["data"].dt.date.between(de, ate)]
    return [f"De {de:%d/%m/%Y} a {ate:%d/%m/%Y} · {fato}" for fato in resumo_vendas(recorte)]


DATAS = {
    "inicio": {"type": "string", "format": "date", "description": "Primeiro dia, AAAA-MM-DD."},
    "fim": {"type": "string", "format": "date", "description": "Último dia, AAAA-MM-DD."},
}

CATALOGO = {
    "resumo_vendas": (
        resumo_vendas,
        "Indicadores gerais, receita, ticket, pedidos, clientes e unidades vendidas.",
        {},
    ),
    "receita_mensal": (
        receita_mensal,
        "Receita por mês e meses com maior e menor faturamento.",
        {},
    ),
    "cancelamentos": (
        cancelamentos,
        "Total de pedidos, cancelados e taxa de cancelamento em percentual.",
        {},
    ),
    "media_por_cliente": (
        media_por_cliente,
        "Receita média por comprador distinto com compra concluída.",
        {},
    ),
    "principais_cidades": (
        principais_cidades,
        "Até cinco cidades com maior receita de vendas concluídas.",
        {},
    ),
    "vendas_por_periodo": (
        vendas_por_periodo,
        "Indicadores para um intervalo específico, inclusive um mês ou trimestre. Ambas as datas são inclusivas.",
        DATAS,
    ),
}

FERRAMENTAS = [
    {
        "type": "function",
        "function": {
            "name": nome,
            "description": descricao,
            "parameters": {
                "type": "object",
                "properties": campos,
                "required": list(campos),
                "additionalProperties": False,
            },
        },
    }
    for nome, (_, descricao, campos) in CATALOGO.items()
]


def executar(nome: str, argumentos: str, df: pd.DataFrame) -> list[str]:
    if nome not in CATALOGO:
        raise ValueError("Ferramenta desconhecida.")
    funcao, _, campos = CATALOGO[nome]
    try:
        params = json.loads(argumentos)
    except (json.JSONDecodeError, TypeError, RecursionError):
        raise ValueError("Argumentos JSON inválidos.") from None
    if not isinstance(params, dict) or params.keys() != campos.keys():
        raise ValueError("Os parâmetros não correspondem à ferramenta.")
    return funcao(df, **params)
