"""Coletor RSS: normalização, janela, limites e falhas, sem rede."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx
import pytest

from jornal_das_seis.coletores.base import ErroColeta, coletar_todas
from jornal_das_seis.coletores.normalizacao import cortar, gerar_id, limpar_html, link_canonico
from jornal_das_seis.coletores.rss import ColetorRSS
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.http import USER_AGENT

FIXTURES = Path(__file__).parent / "fixtures" / "feeds"
AGORA = datetime(2026, 11, 10, 15, 0, tzinfo=UTC)  # 12:00 em Brasília


def _fonte(**mudancas) -> Fonte:
    dados = {
        "secao": "tecnologia",
        "nome": "Fictício",
        "tipo": "rss",
        "url": "https://ficticio.example/feed/",
        "modo": "resumo",
        "idioma": "pt",
    }
    return Fonte(**{**dados, **mudancas})


def _cliente(conteudo: bytes, status: int = 200, pedidos: list | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if pedidos is not None:
            pedidos.append(request)
        return httpx.Response(status, content=conteudo)

    return httpx.Client(transport=httpx.MockTransport(handler))


WORDPRESS = (FIXTURES / "wordpress.xml").read_bytes()


# --- normalização --------------------------------------------------------------


def test_link_canonico_remove_rastreamento_e_fragmento():
    assert (
        link_canonico("HTTPS://Ficticio.Example/a?utm_source=rss&id=7&utm_medium=x#c")
        == "https://ficticio.example/a?id=7"
    )


def test_link_canonico_remove_outros_rastreadores_comuns():
    # Caso real (BBC, 10/11/2026): at_medium/at_campaign em vez de utm_*
    assert (
        link_canonico("https://bbc.example/news/a?at_medium=RSS&at_campaign=rss&fbclid=x&gclid=y")
        == "https://bbc.example/news/a"
    )


def test_item_repetido_no_mesmo_feed_entra_uma_vez():
    repetido = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>X</title>
    <item><title>A</title><link>https://x.example/a?at_medium=RSS</link>
      <pubDate>Tue, 10 Nov 2026 11:45:00 GMT</pubDate></item>
    <item><title>A</title><link>https://x.example/a?at_medium=RSS</link>
      <pubDate>Tue, 10 Nov 2026 11:45:00 GMT</pubDate></item></channel></rss>"""
    itens = ColetorRSS(_fonte()).coletar(_cliente(repetido), AGORA)
    assert [i.titulo for i in itens] == ["A"]


def test_id_e_estavel_com_ou_sem_rastreamento():
    assert gerar_id("https://x.example/a?utm_source=rss") == gerar_id("https://x.example/a")
    assert gerar_id("https://x.example/a") != gerar_id("https://x.example/b")


def test_limpar_html_remove_tags_e_decodifica_entidades():
    assert limpar_html("<p>O <b>chip</b> &quot;novo&quot; &amp; bom</p>") == 'O chip "novo" & bom'


def test_cortar_respeita_palavras():
    texto = "palavra " * 100
    cortado = cortar(texto, 50)
    assert len(cortado) <= 51 and cortado.endswith("…")
    assert not cortado[:-1].endswith(" ")
    assert cortar("curto", 50) == "curto"


# --- coleta ----------------------------------------------------------------------


def test_coleta_normaliza_e_respeita_a_janela():
    itens = ColetorRSS(_fonte(), janela=timedelta(hours=36)).coletar(_cliente(WORDPRESS), AGORA)

    assert [i.titulo for i in itens] == [
        "Chip fictício & placa imaginária chegam ao mercado",
        "Notícia de ontem à noite",
    ]  # a "antiga" (06/11) ficou fora da janela de 36 h
    primeiro = itens[0]
    assert str(primeiro.link) == "https://ficticio.example/2026/11/chip?id=7"
    assert primeiro.trecho == 'O chip fictício promete desempenho "inédito" em testes inventados.'
    assert primeiro.publicado_em == datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
    assert primeiro.secao == "tecnologia" and primeiro.fonte == "Fictício"
    assert primeiro.modo == "resumo" and primeiro.idioma == "pt"


def test_modo_titulo_nao_guarda_trecho():
    # D-010: o conteúdo de fontes sem termos claros nem chega perto do LLM.
    itens = ColetorRSS(_fonte(modo="titulo")).coletar(_cliente(WORDPRESS), AGORA)
    assert itens and all(i.trecho == "" and i.modo == "titulo" for i in itens)


def test_max_itens_limita_os_mais_recentes():
    itens = ColetorRSS(_fonte(max_itens=1)).coletar(_cliente(WORDPRESS), AGORA)
    assert [i.titulo for i in itens] == ["Chip fictício & placa imaginária chegam ao mercado"]


def test_atom_tambem_funciona():
    atom = (FIXTURES / "atom.xml").read_bytes()
    [item] = ColetorRSS(_fonte(secao="ia", idioma="en")).coletar(_cliente(atom), AGORA)
    assert item.titulo == "Modelo imaginário aprende a contar piadas"
    assert item.trecho == "Um modelo inventado foi treinado em dados fictícios."


def test_usa_o_user_agent_do_projeto():
    pedidos: list[httpx.Request] = []
    ColetorRSS(_fonte()).coletar(_cliente(WORDPRESS, pedidos=pedidos), AGORA)
    assert len(pedidos) == 1  # uma requisição por fonte
    assert pedidos[0].headers["user-agent"] == USER_AGENT


def test_feed_sem_nenhuma_data_entra_limitado():
    sem_datas = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>X</title>
    <item><title>A</title><link>https://x.example/a</link></item>
    <item><title>B</title><link>https://x.example/b</link></item>
    <item><title>C</title><link>https://x.example/c</link></item></channel></rss>"""
    itens = ColetorRSS(_fonte(max_itens=2)).coletar(_cliente(sem_datas), AGORA)
    assert [i.titulo for i in itens] == ["A", "B"]
    assert all(i.publicado_em is None for i in itens)


def test_http_de_erro_vira_erro_de_coleta():
    with pytest.raises(ErroColeta, match="HTTP 500"):
        ColetorRSS(_fonte()).coletar(_cliente(b"", status=500), AGORA)


def test_feed_quebrado_vira_erro_de_coleta():
    with pytest.raises(ErroColeta, match="feed inválido"):
        ColetorRSS(_fonte()).coletar(_cliente(b"<html>nada de rss"), AGORA)


# --- várias fontes ---------------------------------------------------------------


def test_falha_de_uma_fonte_nao_derruba_as_outras():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "quebrada.example":
            return httpx.Response(503)
        return httpx.Response(200, content=WORDPRESS)

    cliente = httpx.Client(transport=httpx.MockTransport(handler))
    fontes = [
        _fonte(nome="Quebrada", url="https://quebrada.example/feed"),
        _fonte(nome="Boa"),
    ]
    resultado = coletar_todas(fontes, cliente, AGORA)

    assert [f.fonte for f in resultado.falhas] == ["Quebrada"]
    assert "HTTP 503" in resultado.falhas[0].erro
    assert {i.fonte for i in resultado.itens} == {"Boa"}


@pytest.mark.parametrize(
    ("bruto", "esperado"),
    [
        # 02/12: Agência Brasil, Senado e Câmara às vezes codificam o HTML duas vezes
        ("cria&amp;ccedil;&amp;atilde;o", "criação"),
        ("Eun&amp;iacute;cio Oliveira", "Eunício Oliveira"),
        ("1&amp;ordm; de junho", "1º de junho"),
    ],
)
def test_limpar_html_decodifica_entidades_codificadas_duas_vezes(bruto, esperado):
    assert limpar_html(bruto) == esperado
