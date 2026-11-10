"""Fontes privadas (cidades, D-009/D-019): fora do Git e fora dos logs públicos.

Todas as cidades e URLs aqui são fictícias.
"""

import io
import logging
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest

from jornal_das_seis.coletores.base import coletar_todas
from jornal_das_seis.fontes import carregar_todas_fontes, textos_privados
from jornal_das_seis.log import configurar_logs

AGORA = datetime(2026, 11, 10, 15, 0, tzinfo=UTC)
RAIZ = Path(__file__).parent.parent

PRIVADAS = """
[[fonte]]
secao = "cidades"
nome = "Prefeitura de Vila Inventada"
cidade = "Vila Inventada"
tipo = "rss"
url = "https://www.vilainventada.example/feed/"
modo = "resumo"
idioma = "pt"

[[fonte]]
secao = "cidades"
nome = "Prefeitura de Serra Fictícia"
cidade = "Serra Fictícia"
tipo = "rss"
url = "https://noticias.serraficticia.example/rss"
modo = "resumo"
idioma = "pt"
"""


@pytest.fixture
def arquivo_privado(tmp_path) -> Path:
    arquivo = tmp_path / "cidades.local.toml"
    arquivo.write_text(PRIVADAS, encoding="utf-8")
    return arquivo


def test_junta_publicas_e_privadas_marcando_as_privadas(arquivo_privado):
    fontes = carregar_todas_fontes(RAIZ / "fontes" / "fontes.toml", arquivo_privado)
    privadas = [f for f in fontes if f.privada]

    assert [f.nome for f in privadas] == [
        "Prefeitura de Vila Inventada",
        "Prefeitura de Serra Fictícia",
    ]
    assert [f.rotulo_publico for f in privadas] == ["cidade 1", "cidade 2"]
    assert all(not f.privada and f.rotulo_publico == f.nome for f in fontes if f not in privadas)


def test_sem_arquivo_privado_carrega_so_as_publicas(tmp_path):
    fontes = carregar_todas_fontes(RAIZ / "fontes" / "fontes.toml", tmp_path / "nao-existe.toml")
    assert fontes and not any(f.privada for f in fontes)


def test_caminho_padrao_vem_da_variavel_de_ambiente(arquivo_privado, monkeypatch):
    monkeypatch.setenv("JORNAL_FONTES_PRIVADAS", str(arquivo_privado))
    fontes = carregar_todas_fontes(RAIZ / "fontes" / "fontes.toml")
    assert any(f.privada for f in fontes)


def test_arquivo_padrao_das_cidades_e_ignorado_pelo_git():
    gitignore = (RAIZ / ".gitignore").read_text(encoding="utf-8")
    assert "*.local.toml" in gitignore


def test_fonte_privada_nao_pode_ser_declarada_no_arquivo_publico(tmp_path):
    publico = tmp_path / "fontes.toml"
    conteudo = PRIVADAS.replace('idioma = "pt"', 'idioma = "pt"\nprivada = true', 1)
    publico.write_text(conteudo, encoding="utf-8")
    with pytest.raises(ValueError, match="privada"):
        carregar_todas_fontes(publico, tmp_path / "nao-existe.toml")


def test_falha_de_fonte_privada_aparece_so_pelo_rotulo(arquivo_privado):
    fontes = [
        f
        for f in carregar_todas_fontes(RAIZ / "fontes" / "fontes.toml", arquivo_privado)
        if f.privada
    ]
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))

    resultado = coletar_todas(fontes, cliente, AGORA, publico=True)

    texto = repr(resultado.falhas)
    assert [f.fonte for f in resultado.falhas] == ["cidade 1", "cidade 2"]
    for proibido in ("Vila Inventada", "Serra Fictícia", "vilainventada", "serraficticia"):
        assert proibido not in texto


def test_modo_local_mostra_os_nomes(arquivo_privado):
    fontes = [
        f
        for f in carregar_todas_fontes(RAIZ / "fontes" / "fontes.toml", arquivo_privado)
        if f.privada
    ]
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500)))
    resultado = coletar_todas(fontes, cliente, AGORA)  # padrão: execução local
    assert resultado.falhas[0].fonte == "Prefeitura de Vila Inventada"


def test_logs_redigem_nomes_e_enderecos_das_fontes_privadas(arquivo_privado):
    fontes = carregar_todas_fontes(RAIZ / "fontes" / "fontes.toml", arquivo_privado)
    raiz = logging.getLogger()
    antes = raiz.handlers[:], raiz.level
    buffer = io.StringIO()
    try:
        configurar_logs(textos_privados(fontes), stream=buffer)
        logging.getLogger("jornal_das_seis").warning(
            "falha em Prefeitura de Vila Inventada (www.vilainventada.example) e Serra Fictícia"
        )
    finally:
        raiz.handlers, nivel = antes
        raiz.setLevel(nivel)

    texto = buffer.getvalue()
    assert "Vila Inventada" not in texto
    assert "vilainventada" not in texto
    assert "Serra Fictícia" not in texto
