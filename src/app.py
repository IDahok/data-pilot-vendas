"""Interface Streamlit do Data Pilot."""

from html import escape

import pandas as pd
import streamlit as st

from src import chat, metricas, preparo
from src.formatos import moeda, percentual
from src.graficos import grafico_cidades, grafico_mensal

PAINEL = "Painel de vendas"
CONVERSA = "Converse com os dados"
MARCA = """
<div class="marca">
 <span class="icone" aria-hidden="true">near_me</span>
 Data Pilot
</div>
"""


def navegar(pagina):
    st.session_state.pagina = pagina


def limpar_filtros(minimo, maximo):
    st.session_state.periodo = (minimo, maximo)
    st.session_state.categorias = []
    st.session_state.canais = []


def lateral(df: pd.DataFrame):
    st.session_state.setdefault("pagina", PAINEL)
    st.html(MARCA)
    with st.container(key="menu", gap="xxsmall"):
        for nome, icone in [(PAINEL, "grid_view"), (CONVERSA, "forum")]:
            st.button(
                nome,
                icon=f":material/{icone}:",
                width="stretch",
                type="primary" if st.session_state.pagina == nome else "tertiary",
                on_click=navegar,
                args=(nome,),
            )
    st.html('<div class="secao">Filtros</div>')
    minimo, maximo = df.data.min().date(), df.data.max().date()
    periodo = st.date_input(
        "Período",
        (minimo, maximo),
        min_value=minimo,
        max_value=maximo,
        format="DD/MM/YYYY",
        key="periodo",
        quick_select_options=False,
    )
    categorias = st.multiselect(
        "Categoria",
        sorted(df.categoria.unique()),
        placeholder="Todas as categorias",
        key="categorias",
    )
    canais = st.multiselect(
        "Canal de venda",
        sorted(df.canal.unique()),
        format_func=str.capitalize,
        placeholder="Todos os canais",
        key="canais",
    )
    st.button(
        "Limpar filtros",
        icon=":material/restart_alt:",
        on_click=limpar_filtros,
        args=(minimo, maximo),
        width="stretch",
    )
    st.html(f'<div class="fonte"><b>sales.csv</b><br>{len(df)} registros tratados</div>')
    if len(periodo) != 2:
        st.info("Selecione as duas datas do período.")
        st.stop()
    inicio, fim = periodo
    filtros = " · ".join(
        [
            f"{inicio:%d/%m/%Y} a {fim:%d/%m/%Y}",
            ", ".join(categorias) or "Todas as categorias",
            ", ".join(canais).capitalize() or "Todos os canais",
        ]
    )
    return metricas.filtrar(df, inicio, fim, categorias, canais), filtros


def cabecalho(titulo, filtros):
    st.html(f"<h1>{titulo}</h1><div class='subtitulo'>{escape(filtros)}</div>")


def indicadores(r: dict):
    destaques = [
        ("Receita total", moeda(r["receita"]), "trending_up"),
        ("Pedidos concluídos", r["concluidos"], "shopping_bag"),
        ("Ticket médio", moeda(r["ticket"]), "confirmation_number"),
        ("Receita média por cliente", moeda(r["por_cliente"]), "group"),
    ]
    cards = "".join(
        f'<div class="card"><div class="rotulo">'
        f'<span class="icone" aria-hidden="true">{icone}</span>'
        f"{nome}</div><strong>{valor}</strong></div>"
        for nome, valor, icone in destaques
    )
    st.html(f'<div class="indicadores">{cards}</div>')


def painel(df: pd.DataFrame, filtros: str):
    with st.container(horizontal=True, vertical_alignment="center"):
        with st.container():
            cabecalho(PAINEL, filtros)
        st.download_button(
            "Exportar CSV",
            data=preparo.csv_brasileiro(df),
            file_name="vendas_filtradas.csv",
            mime="text/csv",
            icon=":material/download:",
            disabled=df.empty,
            on_click="ignore",
            help="Baixar os registros tratados do filtro atual, incluindo os cancelados.",
        )
    if df.empty:
        st.info("Nenhum pedido encontrado. Altere o período ou limpe os filtros.")
        return
    r = metricas.resumo(df)
    indicadores(r)
    if r["concluidos"]:
        with st.container(key="graficos"):
            mensal, cidades = st.columns([1.45, 1])
            for coluna, titulo, descricao, grafico in [
                (mensal, "Receita mensal", "Faturamento dos pedidos concluídos", grafico_mensal),
                (cidades, "Top 5 cidades", "Maior receita em pedidos concluídos", grafico_cidades),
            ]:
                with coluna.container(border=True, gap="xsmall"):
                    st.html(f"<h2>{titulo}</h2><div class='subtitulo'>{descricao}</div>")
                    st.plotly_chart(
                        grafico(df),
                        theme=None,
                        width="stretch",
                        alt=titulo,
                        config={"displayModeBar": False, "scrollZoom": False},
                    )
    else:
        st.info("Há apenas pedidos cancelados neste recorte.")
    detalhes = [
        ("Unidades vendidas", r["unidades"]),
        ("Clientes únicos", r["clientes"]),
        ("Pedidos cancelados", f"{r['cancelados']} de {r['pedidos']}"),
        ("Taxa de cancelamento", percentual(r["taxa"])),
    ]
    itens = "".join(f"<div>{nome}<strong>{valor}</strong></div>" for nome, valor in detalhes)
    st.html(f'<div class="detalhes">{itens}</div>')
    with st.expander("Como os indicadores são calculados?", icon=":material/info:"):
        st.write(
            "A receita soma quantidade × preço unitário dos pedidos concluídos. "
            "O ticket médio divide essa receita pelos pedidos concluídos distintos. "
            "A receita por cliente usa os compradores únicos como divisor."
        )
        st.write(
            "A taxa de cancelamento divide os pedidos cancelados pelo total de pedidos distintos "
            "dos filtros ativos. O CSV exportado preserva os dois status."
        )


def conversa(df: pd.DataFrame, filtros: str):
    chave, modelo = chat.configuracao()
    cabecalho(CONVERSA, filtros)
    if st.session_state.get("contexto") != filtros:
        st.session_state.contexto = filtros
        st.session_state.historico = []
    historico = st.session_state.historico
    with st.container(horizontal=True, vertical_alignment="center"):
        st.badge(f"OpenRouter · {modelo}", color="green" if chave else "gray")
        if historico:
            st.button("Limpar conversa", icon=":material/delete:", on_click=historico.clear)
    if df.empty:
        st.info("Ajuste os filtros para incluir pedidos na conversa.")
    elif not chave:
        st.info(
            "Para ativar o chat, configure OPENROUTER_API_KEY no arquivo .env e recarregue a página."
        )
    if not historico and not df.empty:
        with st.container(border=True, key="sugestoes"):
            st.subheader("Perguntas para explorar", anchor=False)
            st.write("• Qual foi a receita média por cliente?")
            st.write("• Quais cidades tiveram maior faturamento?")
            primeiro_mes = df.loc[df.mes == df.mes.min()]
            st.write(
                f"• Quanto vendemos de {primeiro_mes.data.min():%d/%m/%Y} a {primeiro_mes.data.max():%d/%m/%Y}?"
            )
            st.caption(
                "Cada pergunta usa os filtros atuais. Alterar a seleção reinicia a conversa."
            )
    for papel, texto in historico:
        with st.chat_message(papel):
            st.text(texto)
    pergunta = st.chat_input(
        "Pergunte sobre as vendas", disabled=not chave or df.empty, max_chars=1200
    )
    if pergunta and pergunta.strip():
        historico.append(("user", pergunta))
        with st.chat_message("user"):
            st.text(pergunta)
        with st.spinner("Consultando as ferramentas de vendas…"):
            resposta = chat.responder(pergunta, df, filtros)
        historico.append(("assistant", resposta))
        st.rerun()


def main():
    st.set_page_config(
        page_title="Data Pilot | Vendas", page_icon=":material/explore:", layout="wide"
    )
    st.html(preparo.RAIZ / "src" / "estilo.css")
    try:
        base = preparo.processar(preparo.ler_original())
    except FileNotFoundError:
        st.error("Coloque o arquivo sales.csv na raiz do projeto e recarregue a página.")
        return
    except (ValueError, OSError) as erro:
        st.error(f"Não foi possível preparar as vendas. {erro}")
        return
    with st.sidebar:
        df, filtros = lateral(base)
    if st.session_state.pagina == PAINEL:
        painel(df, filtros)
    else:
        conversa(df, filtros)
