"""Coletor football-data.org. Respostas sintéticas com a estrutura da v4 (D-016)."""

import io
import logging
from datetime import UTC, datetime

import httpx
import pytest
from pydantic import SecretStr

from jornal_das_seis.coletores.base import ErroColeta, coletar_todas
from jornal_das_seis.coletores.futebol import ColetorFutebol
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.log import configurar_logs

TOKEN = "token-ficticio-0123456789abcdef"
# 06:00 em Brasília de 11/11/2026 = 09:00 UTC
AGORA = datetime(2026, 11, 11, 9, 0, tzinfo=UTC)
FONTE = Fonte(
    secao="futebol",
    nome="football-data.org",
    tipo="football_data",
    url="https://api.football-data.org/v4/matches",
    modo="titulo",
    idioma="pt",
    competicoes=["BSA", "PL", "CL"],
)


def _partida(id_, codigo, utc, status, casa=None, fora=None, mandante="Time A", visitante="Time B"):
    return {
        "id": id_,
        "utcDate": utc,
        "status": status,
        "competition": {
            "code": codigo,
            "name": {
                "BSA": "Campeonato Brasileiro Série A",
                "PL": "Premier League",
                "CL": "UEFA Champions League",
            }[codigo],
        },
        "homeTeam": {"name": f"{mandante} FC", "shortName": mandante},
        "awayTeam": {"name": f"{visitante} FC", "shortName": visitante},
        "score": {"fullTime": {"home": casa, "away": fora}},
    }


RESPOSTA = {
    "matches": [
        # anteontem em Brasília: fora
        _partida(1, "PL", "2026-11-09T15:00:00Z", "FINISHED", 1, 0),
        # ontem 16:00 em Brasília: resultado
        _partida(2, "BSA", "2026-11-10T19:00:00Z", "FINISHED", 2, 1, "Mandante", "Visitante"),
        # ontem 21:30 em Brasília = 00:30 UTC de HOJE: ainda é resultado de ontem
        _partida(3, "BSA", "2026-11-11T00:30:00Z", "FINISHED", 0, 0, "Noturno", "Madrugada"),
        # ontem: adiado, sem placar
        _partida(4, "PL", "2026-11-10T20:00:00Z", "POSTPONED"),
        # hoje 22:00 em Brasília = 01:00 UTC de amanhã: ainda é jogo de hoje
        _partida(7, "PL", "2026-11-12T01:00:00Z", "TIMED", None, None, "Tarde", "Noite"),
        # hoje 17:00 em Brasília: jogo do dia, sem placar
        _partida(5, "CL", "2026-11-11T20:00:00Z", "TIMED", None, None, "Casa", "Fora"),
        # amanhã em Brasília: fora
        _partida(6, "CL", "2026-11-12T20:00:00Z", "SCHEDULED"),
    ]
}


def _cliente(resposta=RESPOSTA, status=200, pedidos: list | None = None) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        if pedidos is not None:
            pedidos.append(request)
        return httpx.Response(status, json=resposta)

    return httpx.Client(transport=httpx.MockTransport(handler))


def _coletar(**kw):
    return ColetorFutebol(FONTE, token=SecretStr(TOKEN)).coletar(_cliente(**kw), AGORA)


def test_uma_requisicao_com_token_no_cabecalho_e_janela_utc():
    pedidos: list[httpx.Request] = []
    _coletar(pedidos=pedidos)

    assert len(pedidos) == 1
    req = pedidos[0]
    assert req.headers["x-auth-token"] == TOKEN
    assert TOKEN not in str(req.url)  # nunca na URL
    assert req.url.params["competitions"] == "BSA,PL,CL"
    assert req.url.params["dateFrom"] == "2026-11-09"  # anteontem
    # dateTo é EXCLUSIVO (confirmado na API em 10/11/2026): pedir até depois de amanhã
    # para incluir jogos de hoje à noite em Brasília, que já são "amanhã" em UTC.
    assert req.url.params["dateTo"] == "2026-11-13"


def test_separa_resultados_de_ontem_e_jogos_de_hoje_pelo_horario_de_brasilia():
    partidas = {p.id: p for p in _coletar()}

    assert set(partidas) == {2, 3, 4, 5, 7}  # 1 (anteontem) e 6 (amanhã) ficam fora
    assert partidas[7].momento == "hoje"
    assert partidas[2].momento == "ontem" and (
        partidas[2].gols_mandante,
        partidas[2].gols_visitante,
    ) == (2, 1)
    assert partidas[3].momento == "ontem"  # 00:30 UTC de hoje = 21:30 de ontem em Brasília
    assert partidas[5].momento == "hoje" and partidas[5].mandante == "Casa"
    assert partidas[2].competicao == "BSA"
    assert partidas[2].nome_competicao == "Campeonato Brasileiro Série A"


def test_placar_ausente_nunca_vira_zero():
    partidas = {p.id: p for p in _coletar()}
    assert partidas[4].status == "POSTPONED"
    assert partidas[4].gols_mandante is None and partidas[4].gols_visitante is None
    assert partidas[5].gols_mandante is None  # jogo de hoje ainda sem placar
    # 0 x 0 de verdade continua 0 x 0
    assert (partidas[3].gols_mandante, partidas[3].gols_visitante) == (0, 0)


def test_dia_sem_jogos_devolve_lista_vazia():
    assert _coletar(resposta={"matches": []}) == []


@pytest.mark.parametrize(
    ("status", "mensagem"),
    [(429, "limite de requisições"), (403, "acesso restrito"), (500, "HTTP 500")],
)
def test_erros_viram_mensagens_claras_sem_token(status, mensagem):
    with pytest.raises(ErroColeta, match=mensagem) as exc:
        _coletar(resposta={"message": "x"}, status=status)
    assert TOKEN not in str(exc.value)


def test_sem_token_falha_sem_fazer_requisicao():
    pedidos: list[httpx.Request] = []
    with pytest.raises(ErroColeta, match="FOOTBALL_DATA_TOKEN"):
        ColetorFutebol(FONTE, token=None).coletar(_cliente(pedidos=pedidos), AGORA)
    assert pedidos == []


def test_formato_inesperado():
    with pytest.raises(ErroColeta, match="formato inesperado"):
        _coletar(resposta={"matches": [{"id": 1}]})


def test_token_nao_aparece_nos_logs():
    raiz = logging.getLogger()
    antes = raiz.handlers[:], raiz.level
    buffer = io.StringIO()
    try:
        configurar_logs([TOKEN], stream=buffer)
        logging.getLogger("httpx").setLevel(logging.DEBUG)  # pior caso: httpx verboso
        _coletar()
        logging.getLogger("jornal_das_seis").info("cabeçalho: %s", TOKEN)
    finally:
        raiz.handlers, nivel = antes
        raiz.setLevel(nivel)
        logging.getLogger("httpx").setLevel(logging.WARNING)
    assert TOKEN not in buffer.getvalue()


def test_coletar_todas_separa_partidas():
    resultado = coletar_todas([FONTE], _cliente(), AGORA, token_futebol=SecretStr(TOKEN))
    assert len(resultado.partidas) == 5 and resultado.itens == [] and resultado.falhas == []
