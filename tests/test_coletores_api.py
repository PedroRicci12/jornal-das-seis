"""Coletores de API: Hacker News e BCB SGS. Respostas sintéticas (D-016)."""

from datetime import UTC, date, datetime

import httpx
import pytest

from jornal_das_seis.coletores.base import ErroColeta, coletar_todas
from jornal_das_seis.coletores.bcb import ColetorBCB
from jornal_das_seis.coletores.hackernews import ColetorHackerNews
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.http import USER_AGENT

AGORA = datetime(2026, 11, 10, 15, 0, tzinfo=UTC)
HN = Fonte(
    secao="tecnologia",
    nome="Hacker News",
    tipo="hackernews",
    url="https://hacker-news.firebaseio.com/v0",
    modo="titulo",
    idioma="en",
    max_itens=3,
)
SELIC = Fonte(
    secao="economia",
    nome="Selic meta",
    tipo="bcb_sgs",
    url="https://api.bcb.gov.br/dados/serie/bcdata.sgs.432/dados",
    modo="titulo",
    idioma="pt",
    unidade="% a.a.",
)


def _hn_handler(pedidos: list):
    itens = {
        101: {
            "id": 101,
            "type": "story",
            "title": "Show HN: um projeto fictício",
            "url": "https://ficticio.example/projeto?utm_source=hn",
            "time": 1794312000,
        },
        102: {
            "id": 102,
            "type": "story",
            "title": "Ask HN: pergunta inventada?",
            "time": 1794308400,
        },  # sem url: aponta para a discussão
        103: {
            "id": 103,
            "type": "story",
            "title": "Terceira história",
            "url": "https://x.example/3",
            "time": 1794304800,
        },
    }

    def handler(request: httpx.Request) -> httpx.Response:
        pedidos.append(request)
        if request.url.path.endswith("/topstories.json"):
            return httpx.Response(200, json=[101, 102, 103, 104, 105, 106])
        item_id = int(request.url.path.rsplit("/", 1)[1].removesuffix(".json"))
        return httpx.Response(200, json=itens.get(item_id))

    return handler


def test_hacker_news_busca_lista_e_os_n_primeiros():
    pedidos: list[httpx.Request] = []
    cliente = httpx.Client(transport=httpx.MockTransport(_hn_handler(pedidos)))
    itens = ColetorHackerNews(HN).coletar(cliente, AGORA)

    # D-014: 1 requisição da lista + max_itens de detalhes
    assert len(pedidos) == 1 + 3
    assert {p.headers["user-agent"] for p in pedidos} == {USER_AGENT}
    assert [i.titulo for i in itens] == [
        "Show HN: um projeto fictício",
        "Ask HN: pergunta inventada?",
        "Terceira história",
    ]
    assert str(itens[0].link) == "https://ficticio.example/projeto"
    assert str(itens[1].link) == "https://news.ycombinator.com/item?id=102"
    assert itens[0].publicado_em == datetime.fromtimestamp(1794312000, tz=UTC)
    assert all(i.modo == "titulo" and i.trecho == "" for i in itens)


def test_hacker_news_ignora_item_que_falha_ou_vem_vazio():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/topstories.json"):
            return httpx.Response(200, json=[1, 2])
        if request.url.path.endswith("/1.json"):
            return httpx.Response(500)
        return httpx.Response(
            200,
            json={
                "id": 2,
                "type": "story",
                "title": "Ok",
                "url": "https://x.example/ok",
                "time": 1794312000,
            },
        )

    cliente = httpx.Client(transport=httpx.MockTransport(handler))
    itens = ColetorHackerNews(HN).coletar(cliente, AGORA)
    assert [i.titulo for i in itens] == ["Ok"]


def test_hacker_news_lista_indisponivel_e_erro_de_coleta():
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(ErroColeta, match="HTTP 503"):
        ColetorHackerNews(HN).coletar(cliente, AGORA)


# --- BCB -------------------------------------------------------------------------


@pytest.mark.parametrize("valor", ["14.25", "14,25"])
def test_bcb_converte_valor_e_data(valor):
    pedidos: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        pedidos.append(request)
        return httpx.Response(200, json=[{"data": "05/11/2026", "valor": valor}])

    cliente = httpx.Client(transport=httpx.MockTransport(handler))
    [ind] = ColetorBCB(SELIC).coletar(cliente, AGORA)

    assert ind.valor == 14.25
    assert ind.data_referencia == date(2026, 11, 5)
    assert ind.nome == "Selic meta" and ind.unidade == "% a.a."
    assert pedidos[0].url.params["formato"] == "json"
    # Janela até hoje (10/11/2026), larga o bastante para séries mensais
    assert pedidos[0].url.params["dataFinal"] == "10/11/2026"
    assert pedidos[0].url.params["dataInicial"] == "12/08/2026"
    assert len(pedidos) == 1


def test_bcb_ignora_datas_futuras():
    # Caso real (10/11/2026): a série 432 vem preenchida até a próxima reunião do Copom.
    dados = [
        {"data": "09/11/2026", "valor": "13.75"},
        {"data": "10/11/2026", "valor": "13.75"},
        {"data": "11/11/2026", "valor": "13.75"},
        {"data": "09/12/2026", "valor": "13.75"},
    ]
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=dados)))
    [ind] = ColetorBCB(SELIC).coletar(cliente, AGORA)
    assert ind.data_referencia == date(2026, 11, 10)


def test_bcb_resposta_vazia_ou_estranha_e_erro_de_coleta():
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[])))
    with pytest.raises(ErroColeta, match="sem dados"):
        ColetorBCB(SELIC).coletar(cliente, AGORA)

    cliente = httpx.Client(
        transport=httpx.MockTransport(lambda r: httpx.Response(200, json=[{"x": 1}]))
    )
    with pytest.raises(ErroColeta, match="formato inesperado"):
        ColetorBCB(SELIC).coletar(cliente, AGORA)


def test_coletar_todas_separa_itens_de_indicadores():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "api.bcb.gov.br":
            return httpx.Response(200, json=[{"data": "05/11/2026", "valor": "14.25"}])
        return _hn_handler([])(request)

    cliente = httpx.Client(transport=httpx.MockTransport(handler))
    resultado = coletar_todas([HN, SELIC], cliente, AGORA)

    assert len(resultado.itens) == 3
    assert [i.nome for i in resultado.indicadores] == ["Selic meta"]
    assert resultado.falhas == []


def test_bcb_repassa_a_marca_de_serie_mensal():
    ipca = Fonte(**{**SELIC.model_dump(), "nome": "IPCA (variação mensal)", "mensal": True})
    cliente = httpx.Client(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json=[{"data": "01/09/2026", "valor": "0.82"}])
        )
    )
    [ind] = ColetorBCB(ipca).coletar(cliente, AGORA)
    assert ind.mensal is True and ind.data_referencia == date(2026, 9, 1)
