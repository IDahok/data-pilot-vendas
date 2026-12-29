"""Testes com os componentes Streamlit, sem acesso ao serviço externo."""

import unittest
from datetime import timedelta
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from src import chat, ferramentas, metricas, preparo
from src.formatos import moeda


class TestInterface(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = preparo.processar(preparo.ler_original())

    def setUp(self):
        self.app = AppTest.from_file(str(preparo.RAIZ / "main.py"), default_timeout=20).run()
        self.assertFalse(self.app.exception)

    def validar_painel(self, recorte):
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.warning)
        html = "\n".join(x.proto.body for x in self.app.get("html"))
        r = metricas.resumo(recorte)
        for valor in ("receita", "ticket", "por_cliente"):
            self.assertIn(moeda(r[valor]), html)
        self.assertIn(f"<strong>{r['concluidos']}</strong>", html)
        self.assertEqual(len(self.app.get("plotly_chart")), 2)

    def test_painel_filtros_e_limpeza(self):
        self.validar_painel(self.base)
        categoria, outra = self.app.multiselect[0].options[:2]
        self.app.multiselect[0].select(categoria).select(outra).run()
        self.validar_painel(self.base.loc[self.base.categoria.isin([categoria, outra])])
        data = self.base.data.median().date()
        inicio = self.base.data.min().date()
        self.app.date_input[0].set_value((inicio, data)).run()
        self.validar_painel(metricas.filtrar(self.base, inicio, data, [categoria, outra]))
        self.app.button[2].click().run()
        self.assertFalse(self.app.multiselect[0].value)
        self.validar_painel(self.base)

    def test_sem_resultados_e_data_incompleta(self):
        inicio = self.base.data.min().date()
        self.app.date_input[0].set_value((inicio,)).run()
        self.assertIn("duas datas", self.app.info[0].value)
        dias = set(self.base.data.dt.date)
        sem_pedido = next(
            dia + timedelta(days=1)
            for dia in sorted(dias)[:-1]
            if dia + timedelta(days=1) not in dias
        )
        self.app.date_input[0].set_value((sem_pedido, sem_pedido)).run()
        self.assertIn("Nenhum pedido", self.app.info[0].value)
        self.assertFalse(self.app.get("plotly_chart"))

    @patch("src.chat.configuracao", return_value=("", chat.MODELO_PADRAO))
    def test_sem_chave(self, _config):
        self.app.button[1].click().run()
        self.assertFalse(self.app.exception)
        self.assertTrue(self.app.chat_input[0].disabled)
        self.assertIn("OPENROUTER_API_KEY", self.app.info[0].value)

    @patch("src.chat.configuracao", return_value=("teste-local", chat.MODELO_PADRAO))
    def test_historico_e_consistencia_com_painel(self, _config):
        categoria = self.app.multiselect[0].options[0]
        self.app.multiselect[0].select(categoria).run()
        recorte = self.base.loc[self.base.categoria == categoria]
        self.validar_painel(recorte)
        self.app.button[1].click().run()

        def consulta_local(pergunta, df, filtros):
            self.assertIn(categoria, filtros)
            fatos = ferramentas.executar("media_por_cliente", "{}", df)
            return fatos[0]

        with patch("src.chat.responder", side_effect=consulta_local):
            self.app.chat_input[0].set_value("Qual a receita média por cliente?").run()
        self.assertFalse(self.app.exception)
        self.assertIn(moeda(metricas.receita_media_por_cliente(recorte)), self.app.text[-1].value)
        self.app.button[-3].click().run()
        self.validar_painel(recorte)
        self.app.button[1].click().run()
        self.assertEqual(len(self.app.chat_message), 2)
        self.app.multiselect[0].unselect(categoria).run()
        self.assertFalse(self.app.chat_message)
