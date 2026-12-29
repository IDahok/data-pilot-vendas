"""Conferência independente usando apenas as linhas originais do sales.csv."""

import csv
import unittest
from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from unittest.mock import patch

import pandas as pd

from src import ferramentas, graficos, preparo
from src import metricas as m
from src.formatos import mes_ano, moeda


def receita(linhas):
    return sum((Decimal(l["preco_unitario"]) * int(l["quantidade"]) for l in linhas), Decimal(0))


def media(valor, divisor):
    return (
        (valor / divisor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        if divisor
        else Decimal(0)
    )


class TestDados(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = preparo.ORIGINAL.read_bytes()
        with preparo.ORIGINAL.open(encoding="utf-8-sig", newline="") as f:
            cls.linhas = list(csv.DictReader(f))
        cls.bruto = preparo.ler_original()
        cls.df = preparo.processar(cls.bruto)

    def test_origem_preservada_e_duplicatas(self):
        # A quantidade de duplicatas é medida sem inserir cópias no conjunto.
        unicas = {tuple(linha.items()) for linha in self.linhas}
        self.assertEqual(len(unicas), len(self.df))
        self.assertEqual(len(self.linhas) - len(unicas), self.bruto.duplicated().sum())
        self.assertEqual(self.original, preparo.ORIGINAL.read_bytes())
        self.assertEqual(self.bruto.to_dict("records"), self.linhas)

    def test_csv_brasileiro_e_releitura(self):
        with preparo.TRATADO.open(encoding="utf-8-sig", newline="") as arquivo:
            leitor = csv.DictReader(arquivo, delimiter=";")
            self.assertEqual(set(leitor.fieldnames), set(preparo.COLUNAS) | {"mes", "receita"})
            for linha in leitor:
                for coluna in preparo.DINHEIRO:
                    self.assertRegex(linha[coluna], r"^\d+,\d{2}$")
        pd.testing.assert_frame_equal(preparo.preparar(self.bruto), preparo.ler_tratado())
        self.assertEqual(preparo.csv_brasileiro(self.df), preparo.TRATADO.read_bytes())

    def test_deduplicacao_considera_todas_as_colunas(self):
        with patch.object(
            self.bruto, "drop_duplicates", wraps=self.bruto.drop_duplicates
        ) as remover:
            preparo.preparar(self.bruto)
            remover.assert_called_once_with()

    def test_todos_os_registros(self):
        originais = list(dict.fromkeys(tuple(linha.items()) for linha in self.linhas))
        for itens, tratado in zip(originais, self.df.itertuples(), strict=True):
            linha = dict(itens)
            self.assertEqual(tratado.pedido_id, linha["pedido_id"])
            self.assertEqual(tratado.data.date().isoformat(), linha["data"])
            self.assertEqual(tratado.mes, linha["data"][:7])
            self.assertEqual(tratado.status, linha["status"].strip().casefold())
            self.assertEqual(tratado.receita, receita([linha]))

    def test_colunas_obrigatorias(self):
        for coluna in preparo.COLUNAS:
            with self.assertRaises(ValueError):
                preparo.preparar(self.bruto.drop(columns=coluna))

    def test_indicadores_por_categoria_e_geral(self):
        for categoria in [None, *self.df.categoria.unique()]:
            linhas = [l for l in self.linhas if not categoria or l["categoria"] == categoria]
            vendas = [l for l in linhas if l["status"].casefold() == "concluido"]
            todos = len({l["pedido_id"] for l in linhas})
            concluidos = len({l["pedido_id"] for l in vendas})
            cancelados = len(
                {l["pedido_id"] for l in linhas if l["status"].casefold() == "cancelado"}
            )
            clientes = len({l["cliente_id"] for l in vendas})
            valor = receita(vendas)
            recorte = self.df if not categoria else self.df.loc[self.df.categoria == categoria]
            with self.subTest(categoria=categoria):
                self.assertEqual(
                    m.resumo(recorte),
                    {
                        "receita": valor,
                        "pedidos": todos,
                        "concluidos": concluidos,
                        "cancelados": cancelados,
                        "clientes": clientes,
                        "taxa": media(Decimal(100) * cancelados, todos),
                        "unidades": sum(int(l["quantidade"]) for l in vendas),
                        "ticket": media(valor, concluidos),
                        "por_cliente": media(valor, clientes),
                    },
                )

    def test_meses_cidades_e_ferramentas(self):
        for chave, funcao, grafico, ferramenta in [
            ("data", m.receita_mensal, graficos.grafico_mensal, ferramentas.receita_mensal),
            ("cidade", m.cinco_cidades, graficos.grafico_cidades, ferramentas.principais_cidades),
        ]:
            totais = defaultdict(Decimal)
            for linha in self.linhas:
                if linha["status"].casefold() == "concluido":
                    nome = linha[chave] if chave == "cidade" else linha[chave][:7]
                    totais[nome] += receita([linha])
            esperado = sorted(totais.items())
            if chave == "cidade":
                esperado = sorted(esperado, key=lambda par: -par[1])[:5]
            self.assertEqual(list(funcao(self.df).items()), esperado)
            traco = grafico(self.df).data[0]
            self.assertEqual(
                list(traco.x if chave == "cidade" else traco.y), [float(v) for _, v in esperado]
            )
            fatos = ferramenta(self.df)
            for pos, (nome, valor) in enumerate(esperado):
                self.assertIn(nome if chave == "cidade" else mes_ano(nome), fatos[pos])
                self.assertIn(moeda(valor), fatos[pos])

    def test_filtros_combinados(self):
        categorias = sorted(self.df.categoria.unique())[:2]
        canal = self.df.canal.iloc[0]
        inicio = self.df.data.min().date()
        fim = self.df.data.median().date()
        recorte = m.filtrar(self.df, inicio, fim, categorias, [canal])
        ids = [
            l["pedido_id"]
            for l in self.linhas
            if l["categoria"] in categorias
            and l["canal"] == canal
            and inicio.isoformat() <= l["data"] <= fim.isoformat()
        ]
        self.assertEqual(recorte.pedido_id.tolist(), ids)

    def test_vazio_e_apenas_cancelados(self):
        cancelados = self.df.loc[self.df.status == "cancelado"]
        vazio = self.df.iloc[:0]
        self.assertEqual(m.taxa_cancelamento(cancelados), 100)
        self.assertFalse(any(m.resumo(vazio).values()))
        for grupo in (vazio, cancelados):
            self.assertEqual(m.receita_total(grupo), 0)
            self.assertEqual(m.ticket_medio(grupo), 0)
            self.assertEqual(m.receita_media_por_cliente(grupo), 0)
            self.assertTrue(m.receita_mensal(grupo).empty)
            self.assertTrue(m.cinco_cidades(grupo).empty)
