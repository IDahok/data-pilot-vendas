"""O transporte é local. As mensagens passam pelo SDK real e pelas métricas do CSV."""

import json
import os
import unittest
from unittest.mock import patch

import httpx
from openrouter import OpenRouter

from src import chat, ferramentas, metricas
from src.formatos import moeda, percentual
from src.preparo import ler_original, processar


def chamada(nome, argumentos=None, id_="consulta"):
    return {
        "type": "function",
        "id": id_,
        "function": {"name": nome, "arguments": json.dumps(argumentos or {})},
    }


class TestChat(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df = processar(ler_original())
        cls.recorte = cls.df.loc[cls.df["categoria"].eq(cls.df["categoria"].iloc[0])]

    def consultar(self, mensagens):
        self.envios = []

        def transporte(req):
            self.assertEqual(req.url.host, "openrouter.ai")
            envio = json.loads(req.content)
            self.envios.append(envio)
            resposta = mensagens[len(self.envios) - 1]
            return httpx.Response(
                200,
                json={
                    "id": "teste",
                    "created": 1,
                    "object": "chat.completion",
                    "model": envio["model"],
                    "system_fingerprint": None,
                    "choices": [
                        {
                            "index": 0,
                            "finish_reason": "tool_calls" if "tool_calls" in resposta else "stop",
                            "message": {"role": "assistant", **resposta},
                        }
                    ],
                },
            )

        http = httpx.Client(transport=httpx.MockTransport(transporte))
        with OpenRouter(api_key="teste-local", client=http) as cliente:
            return chat.conversar(
                cliente, chat.MODELO_PADRAO, "Resuma as vendas.", self.recorte, "Filtro ativo"
            )

    def test_sdk_multiplas_ferramentas_e_filtros(self):
        texto = self.consultar(
            [
                {"tool_calls": [chamada("resumo_vendas"), chamada("cancelamentos", id_="taxa")]},
                {"content": '{"fatos":["f1","f7"]}'},
            ]
        )
        primeira, segunda = self.envios
        self.assertEqual(primeira["model"], "openrouter/free")
        self.assertEqual(primeira["tool_choice"], "auto")
        self.assertEqual(primeira["tools"], ferramentas.FERRAMENTAS)
        self.assertEqual(len(primeira["messages"]), 2)
        receita = moeda(metricas.receita_total(self.recorte))
        self.assertNotIn(receita, str(primeira))
        self.assertNotIn("cliente_id", str(segunda))
        self.assertEqual(
            [x["tool_call_id"] for x in segunda["messages"][-2:]], ["consulta", "taxa"]
        )
        self.assertIn(receita, texto)
        self.assertIn(percentual(metricas.taxa_cancelamento(self.recorte)), texto)

    def test_encadeamento_e_correcao_de_argumentos(self):
        texto = self.consultar(
            [
                {"tool_calls": [chamada("inexistente")]},
                {"tool_calls": [chamada("media_por_cliente", id_="media")]},
                {"content": '{"fatos":["f1"]}'},
            ]
        )
        self.assertIn("erro", self.envios[1]["messages"][-1]["content"])
        self.assertIn(moeda(metricas.receita_media_por_cliente(self.recorte)), texto)

    def test_periodo_inclusivo_sem_ampliar_filtro(self):
        dia = metricas.concluidos(self.recorte).data.iloc[0]
        data = dia.date().isoformat()
        texto = self.consultar(
            [
                {"tool_calls": [chamada("vendas_por_periodo", {"inicio": data, "fim": data})]},
                {"content": '{"fatos":["f1"]}'},
            ]
        )
        esperado = metricas.receita_total(self.recorte.loc[self.recorte.data == dia])
        self.assertIn(moeda(esperado), texto)
        self.assertIn(dia.strftime("%d/%m/%Y"), texto)

    def test_rejeita_resultados_inventados(self):
        for resposta in ['{"fatos":["f1"]}', "Receita sem ferramenta", '{"fatos":[]}']:
            self.assertEqual(self.consultar([{"content": resposta}]), chat.SEM_RESPOSTA)
        for resposta in ['{"fatos":["id_inexistente"]}', "Um valor inventado", '{"fatos":[[]]}']:
            self.assertEqual(
                self.consultar(
                    [
                        {"tool_calls": [chamada("resumo_vendas")]},
                        {"content": resposta},
                    ]
                ),
                chat.SEM_RESPOSTA,
            )

    def test_validacao_de_argumentos(self):
        for args in (
            "{",
            "[]",
            "{}",
            '{"inicio":null,"fim":4}',
            '{"extra":1}',
            '{"inicio":"2025-02-30","fim":"2025-03-01"}',
            '{"inicio":"2025-03-01","fim":"2025-02-01"}',
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                ferramentas.executar("vendas_por_periodo", args, self.df)
        with self.assertRaises(ValueError):
            ferramentas.executar("cancelamentos", '{"campo":1}', self.df)

    def test_limite_de_chamadas(self):
        resposta = self.consultar([{"tool_calls": [chamada("cancelamentos")]}] * 5)
        self.assertIn("limite", resposta)

    def test_sem_chave_nao_usa_rede(self):
        with (
            patch("src.chat.configuracao", return_value=("", chat.MODELO_PADRAO)),
            patch("src.chat.OpenRouter") as cliente,
        ):
            self.assertIn("OPENROUTER_API_KEY", chat.responder("Vendas?", self.df, ""))
            cliente.assert_not_called()

    def test_modelo_padrao_e_precedencia_do_ambiente(self):
        with patch("src.chat.dotenv_values", return_value={}), patch.dict(os.environ, clear=True):
            self.assertEqual(chat.configuracao(), ("", "openrouter/free"))
            os.environ["OPENROUTER_MODEL"] = "  "
            self.assertEqual(chat.configuracao()[1], "openrouter/free")

    def test_indisponibilidade_sem_expor_credencial(self):
        with (
            patch("src.chat.configuracao", return_value=("segredo-local", chat.MODELO_PADRAO)),
            patch("src.chat.OpenRouter") as cliente,
        ):
            enviar = cliente.return_value.__enter__.return_value.chat.send
            enviar.side_effect = httpx.ReadTimeout("segredo-local")
            resposta = chat.responder("Quanto vendemos?", self.df, "")
            self.assertIn("Falha ao consultar", resposta)
            self.assertNotIn("segredo-local", resposta)

    def test_periodo_fora_do_filtro(self):
        dia = self.df.data.min()
        posterior = self.df.loc[self.df.data > dia]
        data = dia.date().isoformat()
        fatos = ferramentas.vendas_por_periodo(posterior, inicio=data, fim=data)
        self.assertIn("Nenhum pedido", fatos[0])
