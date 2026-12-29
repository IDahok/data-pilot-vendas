"""Regras compartilhadas pelo painel e pelas ferramentas do chat."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd


def filtrar(df: pd.DataFrame, inicio: date, fim: date, categorias=(), canais=()) -> pd.DataFrame:
    if inicio > fim:
        raise ValueError("A data inicial deve ser anterior ou igual à final.")
    mascara = df["data"].between(pd.Timestamp(inicio), pd.Timestamp(fim))
    if categorias:
        mascara &= df["categoria"].isin(categorias)
    if canais:
        mascara &= df["canal"].isin(canais)
    return df.loc[mascara]


def concluidos(df: pd.DataFrame) -> pd.DataFrame:
    return df.loc[df["status"].eq("concluido")]


def receita_total(df: pd.DataFrame) -> Decimal:
    return sum(concluidos(df)["receita"], Decimal("0.00"))


def pedidos_totais(df: pd.DataFrame) -> int:
    return int(df["pedido_id"].nunique())


def pedidos_concluidos(df: pd.DataFrame) -> int:
    return pedidos_totais(concluidos(df))


def pedidos_cancelados(df: pd.DataFrame) -> int:
    return pedidos_totais(df.loc[df["status"].eq("cancelado")])


def unidades_vendidas(df: pd.DataFrame) -> int:
    return int(concluidos(df)["quantidade"].sum())


def clientes_unicos(df: pd.DataFrame) -> int:
    return int(concluidos(df)["cliente_id"].nunique())


def _dividir(valor: Decimal, quantidade: int) -> Decimal:
    if not quantidade:
        return Decimal("0.00")
    return (valor / quantidade).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def ticket_medio(df: pd.DataFrame) -> Decimal:
    return _dividir(receita_total(df), pedidos_concluidos(df))


def taxa_cancelamento(df: pd.DataFrame) -> Decimal:
    return _dividir(Decimal(100) * pedidos_cancelados(df), pedidos_totais(df))


def receita_media_por_cliente(df: pd.DataFrame) -> Decimal:
    return _dividir(receita_total(df), clientes_unicos(df))


def receita_mensal(df: pd.DataFrame) -> pd.Series:
    return concluidos(df).groupby("mes", sort=True)["receita"].sum()


def cinco_cidades(df: pd.DataFrame) -> pd.Series:
    por_cidade = concluidos(df).groupby("cidade", sort=True)["receita"].sum()
    return por_cidade.sort_values(ascending=False, kind="stable").head(5)


def resumo(df: pd.DataFrame) -> dict:
    return {
        "receita": receita_total(df),
        "pedidos": pedidos_totais(df),
        "concluidos": pedidos_concluidos(df),
        "cancelados": pedidos_cancelados(df),
        "taxa": taxa_cancelamento(df),
        "unidades": unidades_vendidas(df),
        "clientes": clientes_unicos(df),
        "ticket": ticket_medio(df),
        "por_cliente": receita_media_por_cliente(df),
    }
