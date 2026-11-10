"""Verificador de fontes: robots.txt, feed e falha isolada, sem rede."""

from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from jornal_das_seis.verificacao_fontes import (
    USER_AGENT,
    Candidata,
    Robots,
    carregar_candidatas,
    gerar_tabela,
    verificar_todas,
)

FIXTURES = Path(__file__).parent / "fixtures" / "feeds"
RSS_VALIDO = (FIXTURES / "rss_valido.xml").read_bytes()
RSS_VAZIO = (FIXTURES / "rss_vazio.xml").read_bytes()


def _candidata(url: str, tipo: str = "rss", nome: str = "Fonte") -> Candidata:
    return Candidata(secao="tecnologia", nome=nome, tipo=tipo, url=url)


def _cliente(rotas: dict[str, httpx.Response], pedidos: list | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if pedidos is not None:
            pedidos.append(request)
        chave = f"{request.url.host}{request.url.path}"
        if chave in rotas:
            return rotas[chave]
        return httpx.Response(404)

    return httpx.Client(transport=httpx.MockTransport(handler))


# --- robots.txt --------------------------------------------------------------


def test_feed_permitido_e_lido():
    cliente = _cliente(
        {
            "exemplo.com/robots.txt": httpx.Response(
                200, text="User-agent: *\nDisallow: /privado/"
            ),
            "exemplo.com/feed": httpx.Response(200, content=RSS_VALIDO),
        }
    )
    [r] = verificar_todas([_candidata("https://exemplo.com/feed")], cliente)

    assert r.robots is Robots.PERMITIDO
    assert r.status == 200
    assert r.itens == 2
    assert r.mais_recente == datetime(2026, 11, 10, 10, 30, tzinfo=UTC)
    assert r.erro is None


def test_robots_bloqueando_impede_o_download_do_feed():
    pedidos: list[httpx.Request] = []
    cliente = _cliente(
        {
            "exemplo.com/robots.txt": httpx.Response(200, text="User-agent: *\nDisallow: /"),
            "exemplo.com/feed": httpx.Response(200, content=RSS_VALIDO),
        },
        pedidos,
    )
    [r] = verificar_todas([_candidata("https://exemplo.com/feed")], cliente)

    assert r.robots is Robots.BLOQUEADO
    assert r.status is None  # nem tentou baixar
    assert [p.url.path for p in pedidos] == ["/robots.txt"]


def test_robots_ausente_404_permite():
    # RFC 9309: robots.txt 4xx = sem restrições.
    cliente = _cliente({"exemplo.com/feed": httpx.Response(200, content=RSS_VALIDO)})
    [r] = verificar_todas([_candidata("https://exemplo.com/feed")], cliente)
    assert r.robots is Robots.PERMITIDO


def test_robots_com_erro_de_servidor_conta_como_bloqueado():
    # RFC 9309: robots.txt 5xx = assumir bloqueio total.
    cliente = _cliente(
        {
            "exemplo.com/robots.txt": httpx.Response(503),
            "exemplo.com/feed": httpx.Response(200, content=RSS_VALIDO),
        }
    )
    [r] = verificar_todas([_candidata("https://exemplo.com/feed")], cliente)
    assert r.robots is Robots.INDISPONIVEL
    assert r.status is None


def test_robots_e_pedido_uma_vez_por_host():
    pedidos: list[httpx.Request] = []
    cliente = _cliente(
        {
            "exemplo.com/a": httpx.Response(200, content=RSS_VALIDO),
            "exemplo.com/b": httpx.Response(200, content=RSS_VALIDO),
        },
        pedidos,
    )
    verificar_todas(
        [_candidata("https://exemplo.com/a"), _candidata("https://exemplo.com/b")], cliente
    )
    assert [p.url.path for p in pedidos].count("/robots.txt") == 1


def test_todas_as_requisicoes_usam_o_user_agent_do_projeto():
    pedidos: list[httpx.Request] = []
    cliente = _cliente({"exemplo.com/feed": httpx.Response(200, content=RSS_VALIDO)}, pedidos)
    verificar_todas([_candidata("https://exemplo.com/feed")], cliente)
    assert {p.headers["user-agent"] for p in pedidos} == {USER_AGENT}


# --- feeds e APIs ------------------------------------------------------------


def test_feed_sem_itens():
    cliente = _cliente({"exemplo.com/feed": httpx.Response(200, content=RSS_VAZIO)})
    [r] = verificar_todas([_candidata("https://exemplo.com/feed")], cliente)
    assert r.itens == 0
    assert r.mais_recente is None


def test_api_registra_status_e_tipo_de_conteudo():
    cliente = _cliente({"api.exemplo.com/v1/dados": httpx.Response(200, json={"dados": [1, 2, 3]})})
    [r] = verificar_todas([_candidata("https://api.exemplo.com/v1/dados", tipo="api")], cliente)
    assert r.status == 200
    assert r.tipo_conteudo == "application/json"
    assert r.itens is None


# --- falha isolada -----------------------------------------------------------


def test_falha_de_uma_fonte_nao_derruba_as_outras():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "quebrada.com":
            raise httpx.ConnectError("sem conexão", request=request)
        if request.url.path == "/feed":
            return httpx.Response(200, content=RSS_VALIDO)
        return httpx.Response(404)

    cliente = httpx.Client(transport=httpx.MockTransport(handler))
    quebrada, boa = verificar_todas(
        [
            _candidata("https://quebrada.com/feed", nome="Quebrada"),
            _candidata("https://exemplo.com/feed", nome="Boa"),
        ],
        cliente,
    )
    # Sem rede nem para o robots.txt: tratado como bloqueio, com o motivo.
    assert quebrada.robots is Robots.INDISPONIVEL
    assert quebrada.erro == "robots.txt: ConnectError"
    assert boa.erro is None and boa.itens == 2


def test_falha_ao_baixar_o_feed_fica_registrada_e_isolada():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        if request.url.host == "lenta.com":
            raise httpx.ReadTimeout("timeout", request=request)
        return httpx.Response(200, content=RSS_VALIDO)

    cliente = httpx.Client(transport=httpx.MockTransport(handler))
    lenta, boa = verificar_todas(
        [_candidata("https://lenta.com/feed"), _candidata("https://exemplo.com/feed")], cliente
    )
    assert lenta.robots is None and lenta.erro == "ReadTimeout"
    assert boa.itens == 2


def test_http_de_erro_no_feed_fica_registrado():
    cliente = _cliente({"exemplo.com/feed": httpx.Response(410)})
    [r] = verificar_todas([_candidata("https://exemplo.com/feed")], cliente)
    assert r.status == 410
    assert r.itens is None


# --- arquivo de candidatas e relatório ---------------------------------------


def test_carrega_candidatas_do_toml(tmp_path):
    arquivo = tmp_path / "candidatas.toml"
    arquivo.write_text(
        """
[[fonte]]
secao = "ia"
nome = "Blog Exemplo"
tipo = "rss"
url = "https://exemplo.com/feed"
termos = "https://exemplo.com/termos"
""",
        encoding="utf-8",
    )
    [c] = carregar_candidatas(arquivo)
    assert c.nome == "Blog Exemplo" and c.termos == "https://exemplo.com/termos"


def test_toml_com_tipo_invalido_falha_cedo(tmp_path):
    arquivo = tmp_path / "candidatas.toml"
    arquivo.write_text(
        '[[fonte]]\nsecao = "ia"\nnome = "X"\ntipo = "html"\nurl = "https://x.com"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        carregar_candidatas(arquivo)


def test_tabela_markdown_tem_uma_linha_por_fonte():
    cliente = _cliente({"exemplo.com/feed": httpx.Response(200, content=RSS_VALIDO)})
    resultados = verificar_todas([_candidata("https://exemplo.com/feed", nome="Boa")], cliente)
    tabela = gerar_tabela(resultados)

    linhas = tabela.strip().splitlines()
    assert linhas[0].startswith("| Seção | Fonte |")
    assert len(linhas) == 3  # cabeçalho, separador, 1 fonte
    assert "Boa" in linhas[2] and "permitido" in linhas[2] and "2026-11-10" in linhas[2]
