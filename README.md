# Data Pilot • Vendas

Aplicação em Python para explorar os pedidos de uma loja. O **Painel de vendas** acompanha o faturamento mensal, os cancelamentos e as cidades com maior receita. Em **Converse com os dados**, o modelo do OpenRouter escolhe quais funções Python consultar para responder em português. Os dois menus compartilham as mesmas regras e os mesmos filtros.

![Painel de vendas com os totais anuais, a receita mensal e as cinco cidades com maior faturamento](docs/painel.png)

Na base analisada, dezembro teve a maior receita, com **R$ 85.634,82**. Porto Alegre liderou o ano, com **R$ 74.048,64**. Ao selecionar Eletrônicos, a liderança passou para Salvador, com **R$ 21.131,35**. [Veja o painel filtrado](docs/filtro.png).

## Dados e procedência

O único arquivo de entrada é `sales.csv`, fornecido para este projeto. O registro local de download indica o domínio GitHub, sem identificar o repositório de origem, a autoria ou uma licença. O enunciado e as aulas do desafio Data Pilot da DIO orientaram a implementação. A autoria da base permanece sem confirmação.

**Para reproduzir a análise, coloque uma cópia autorizada de `sales.csv` na raiz do projeto, ao lado de `main.py`.** Os arquivos de dados ficam fora do Git enquanto a permissão de redistribuição estiver indefinida. O programa não baixa nem gera vendas.

A versão usada nas capturas tem 500 registros, 10 colunas e 500 pedidos distintos entre 01/01/2025 e 31/12/2025. Foram encontrados 295 pedidos concluídos e 205 cancelados, sem duplicatas exatas. O SHA-256 do arquivo original é `490423e1a0dfab65558d9e010cf00e48a6fdb6e1a816cec256cc77d432f59bed`.

O original usa UTF-8, campos separados por vírgula, datas em `AAAA-MM-DD` e preços com ponto decimal. Este é o cabeçalho esperado.

```csv
pedido_id,data,produto,categoria,cliente_id,cidade,canal,quantidade,preco_unitario,status
```

## Como executar

O ambiente usado nos testes foi Python 3.12 em Windows. No PowerShell, a partir da raiz do projeto, crie o ambiente e instale as [dependências](requirements.txt).

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Para habilitar o chat, crie uma conta no [OpenRouter](https://openrouter.ai/), gere uma [chave de API](https://openrouter.ai/settings/keys) e copie o [modelo de configuração](.env.example) se ainda não tiver um arquivo local.

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Preencha `OPENROUTER_API_KEY` no `.env` e mantenha `OPENROUTER_MODEL=openrouter/free`. Variáveis de ambiente têm precedência. Sem chave, o painel continua disponível e o campo de perguntas fica desabilitado. Mantenha a chave fora do controle de versão.

Rode o diagnóstico e inicie a aplicação com o Streamlit.

```powershell
.\.venv\Scripts\python.exe -m src.preparo
.\.venv\Scripts\python.exe -m streamlit run main.py
```

Abra o endereço indicado no terminal. Em Linux ou macOS, use `.venv/bin/python` no lugar de `.\.venv\Scripts\python.exe`.

## Como conferir os números

O [preparo](src/preparo.py) verifica o esquema, os campos obrigatórios, as datas, os preços e as quantidades. O Pandas remove linhas idênticas antes de padronizar os status, preservando itens diferentes de um mesmo pedido. O programa acrescenta `mes` e `receita`, salva `data/processed/sales_clean.csv` com ponto e vírgula entre os campos e vírgula decimal, e relê o arquivo nesse formato. O painel também faz esse processo automaticamente e só regrava a saída quando o conteúdo muda.

A coluna de receita registra quantidade × preço unitário de cada linha. As [métricas](src/metricas.py) somam apenas as compras concluídas. O cálculo usa `Decimal` para preservar os centavos. As divisões são arredondadas para duas casas ao final e retornam zero quando o divisor é zero.

| Indicador | Como é calculado | Base completa |
| --- | --- | ---: |
| Receita total | Soma da receita dos pedidos concluídos | R$ 653.416,96 |
| Pedidos concluídos | Contagem distinta de pedido_id concluído | 295 |
| Ticket médio | Receita dividida pelos pedidos concluídos distintos | R$ 2.214,97 |
| Unidades vendidas | Soma das quantidades concluídas | 890 |
| Clientes únicos | Compradores distintos com pedido concluído | 94 |
| Receita média por cliente | Receita dividida pelos clientes únicos | R$ 6.951,24 |
| Taxa de cancelamento | Pedidos cancelados distintos sobre todos os pedidos distintos | 41,00% |

Os valores da tabela descrevem o arquivo identificado acima. A aplicação recalcula os resultados para cada seleção de período, categoria e canal. **Exportar CSV** baixa o recorte tratado, inclusive os cancelamentos. O [gráfico mensal e o ranking de cidades](src/graficos.py) usam o faturamento das vendas concluídas.

## Como o chat consulta os dados

O [chat](src/chat.py) usa o SDK do OpenRouter com [Function Calling](https://openrouter.ai/docs/guides/features/tool-calling) e `tool_choice="auto"`, sem framework de agentes. A primeira solicitação inclui a pergunta, os filtros e o [catálogo de ferramentas](src/ferramentas.py). O modelo escolhe as chamadas. Python valida o nome e os argumentos, executa cada função e devolve os resultados agregados vinculados à chamada. O CSV e os identificadores individuais de clientes ficam no computador.

| Ferramenta | Exemplo de pergunta |
| --- | --- |
| `resumo_vendas` | Qual foi o ticket médio e quantas unidades vendemos? |
| `receita_mensal` | Qual mês teve a maior receita? |
| `cancelamentos` | Quantos pedidos foram cancelados e qual foi a taxa? |
| `media_por_cliente` | Qual foi a receita média por cliente? |
| `principais_cidades` | Quais foram as cinco cidades com maior faturamento? |
| `vendas_por_periodo` | Quanto vendemos de 01/01/2025 a 31/03/2025? |

A ferramenta de período recebe `inicio` e `fim` em `AAAA-MM-DD`. Ela inclui ambas as datas e respeita os filtros ativos. A receita por cliente, o ranking de cidades e a consulta por período são as extensões analíticas do desafio. As capturas documentam o funcionamento da interface.

Para evitar números sem origem, cada resultado gera frases identificadas. O modelo compõe a resposta selecionando e ordenando essas frases. A interface só aceita identificadores gerados na consulta atual. Se o modelo responder em texto livre, selecionar uma chave inexistente ou exceder cinco rodadas, o chat informa a limitação. O histórico fica na sessão do Streamlit e é reiniciado quando os filtros mudam. Cada pergunta é processada de forma independente.

O [roteador gratuito](https://openrouter.ai/openrouter/free) pode variar em tempo de resposta e disponibilidade. Se alterar o modelo, confira o suporte a ferramentas. A [captura do chat sem chave](docs/chat.png) mostra o estado de configuração.

### Conversa com o OpenRouter

Nas consultas reais com `openrouter/free` e `nvidia/nemotron-3.5-super-vl:free`, os dois modelos selecionaram as mesmas ferramentas e retornaram valores iguais aos do painel.

| Pergunta | Ferramenta escolhida | Resultado |
| --- | --- | ---: |
| Qual foi a receita média por cliente? | `media_por_cliente` | R$ 6.951,24 |
| Qual foi a receita de 01/01/2025 a 31/01/2025? | `vendas_por_periodo` | R$ 44.506,19 |

A captura mostra a conversa no Streamlit com o modelo da NVIDIA. O padrão do projeto continua sendo `openrouter/free`.

![Conversa real no Data Pilot sobre a receita média por cliente e o faturamento de janeiro](docs/conversa.png)

## Testes

Com a base original instalada, execute a suíte local. Nenhuma chamada externa é necessária.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

- [Dados e métricas](tests/test_dados.py) compara o arquivo tratado com o original e reconcilia os indicadores e gráficos com uma leitura independente do CSV.
- [Chat](tests/test_chat.py) verifica o protocolo do SDK, chamadas múltiplas, datas inclusivas, parâmetros inválidos e respostas sem sustentação nos resultados.
- [Interface](tests/test_interface.py) verifica os menus, os filtros, a limpeza da seleção, o histórico e a consistência entre o painel e as ferramentas.

Para conferir a integração real após configurar a chave, selecione uma categoria e pergunte pela receita média por cliente. Compare a resposta com o cartão correspondente. Depois, peça o faturamento de um mês específico e confira o valor ao passar o cursor sobre o ponto no gráfico.
