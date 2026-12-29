"""Apresentação em português brasileiro sem depender do locale da máquina."""

from decimal import Decimal

MESES = ("Jan", "Fev", "Mar", "Abr", "Mai", "Jun", "Jul", "Ago", "Set", "Out", "Nov", "Dez")


def moeda(valor: Decimal) -> str:
    return "R$ " + f"{valor:,.2f}".translate(str.maketrans(",.", ".,"))


def percentual(valor: Decimal) -> str:
    return f"{valor:.2f}%".replace(".", ",")


def mes_ano(mes: str) -> str:
    ano, numero = mes.split("-")
    return f"{MESES[int(numero) - 1]}/{ano}"
