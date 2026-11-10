"""Coletor de votações do Senado. JSON sintético com a estrutura real (D-016)."""

from datetime import UTC, datetime

import httpx
import pytest

from jornal_das_seis.coletores.base import ErroColeta
from jornal_das_seis.coletores.senado import ColetorSenadoVotacoes
from jornal_das_seis.fontes import Fonte

AGORA = datetime(2026, 11, 10, 15, 0, tzinfo=UTC)
FONTE = Fonte(
    secao="brasil",
    nome="Senado: votações",
    tipo="senado_votacoes",
    url="https://legis.senado.leg.br/dadosabertos/votacao",
    modo="resumo",
    idioma="pt",
)


def _votacao(codigo: int, materia: int, data: str, **extra) -> dict:
    return {
        "codigoSessaoVotacao": codigo,
        "codigoMateria": materia,
        "dataSessao": data,
        "identificacao": "PL 1/2026",
        "descricaoVotacao": "Votação nominal do projeto fictício.",
        "ementa": "Dispõe sobre um tema <b>inventado</b> para testes.",
        "resultadoVotacao": "A",
        "votos": [{"nomeParlamentar": "Fulano Fictício", "siglaVotoParlamentar": "Sim"}],
        **extra,
    }


def _cliente(dados, pedidos: list | None = None, status: int = 200) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if pedidos is not None:
            pedidos.append(request)
        return httpx.Response(status, json=dados)

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_votacoes_viram_itens():
    pedidos: list[httpx.Request] = []
    dados = [_votacao(7109, 172997, "2026-11-09"), _votacao(7110, 172997, "2026-11-10")]
    itens = ColetorSenadoVotacoes(FONTE).coletar(_cliente(dados, pedidos), AGORA)

    # Uma requisição, cobrindo ontem e hoje (horário de Brasília)
    assert len(pedidos) == 1
    assert pedidos[0].url.params["dataInicio"] == "2026-11-09"
    assert pedidos[0].url.params["dataFim"] == "2026-11-10"

    assert len(itens) == 2
    item = itens[0]
    assert item.titulo == "PL 1/2026: Votação nominal do projeto fictício."
    assert item.trecho == "Dispõe sobre um tema inventado para testes."
    assert str(item.link) == "https://www25.senado.leg.br/web/atividade/materias/-/materia/172997"
    assert item.publicado_em.date().isoformat() in ("2026-11-09", "2026-11-10")
    assert item.secao == "brasil" and item.modo == "resumo"


def test_duas_votacoes_da_mesma_materia_tem_ids_diferentes():
    dados = [_votacao(7109, 172997, "2026-11-09"), _votacao(7110, 172997, "2026-11-09")]
    a, b = ColetorSenadoVotacoes(FONTE).coletar(_cliente(dados), AGORA)
    assert a.id != b.id  # mesmo link, votações distintas


def test_nomes_de_parlamentares_e_codigo_de_resultado_nao_entram_no_item():
    [item] = ColetorSenadoVotacoes(FONTE).coletar(_cliente([_votacao(1, 2, "2026-11-10")]), AGORA)
    texto = item.model_dump_json()
    assert "Fulano" not in texto  # a lista de votos não é usada
    assert '"A"' not in texto  # código de resultado sem documentação: omitido


def test_dia_sem_votacao_devolve_lista_vazia():
    assert ColetorSenadoVotacoes(FONTE).coletar(_cliente([]), AGORA) == []


def test_http_de_erro_e_formato_inesperado():
    with pytest.raises(ErroColeta, match="HTTP 503"):
        ColetorSenadoVotacoes(FONTE).coletar(_cliente([], status=503), AGORA)
    with pytest.raises(ErroColeta, match="formato inesperado"):
        ColetorSenadoVotacoes(FONTE).coletar(_cliente({"erro": "x"}), AGORA)
