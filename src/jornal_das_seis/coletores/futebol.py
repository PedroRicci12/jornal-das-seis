"""Futebol pelo football-data.org (API v4, plano gratuito, D-012).

Uma requisição para as competições configuradas, de anteontem até depois de
amanhã em UTC (o dateTo da API é exclusivo).
O filtro "ontem" e "hoje" é feito localmente, pela data de Brasília: um jogo
às 21:30 de ontem em Brasília acontece às 00:30 de hoje em UTC.

O token vai no cabeçalho X-Auth-Token (documentação oficial), nunca na URL.
"""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx
from pydantic import SecretStr

from jornal_das_seis.coletores.base import ErroColeta
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.http import baixar
from jornal_das_seis.modelos import Partida

FUSO = ZoneInfo("America/Sao_Paulo")
ENCERRADO = {"FINISHED", "AWARDED"}  # só estes têm placar
FORA_DE_ONTEM = {"SCHEDULED", "TIMED"}  # jogo de ontem que nem começou: não é resultado
ERROS = {429: "limite de requisições (HTTP 429)", 403: "acesso restrito (HTTP 403)"}


class ColetorFutebol:
    def __init__(self, fonte: Fonte, token: SecretStr | None) -> None:
        self.fonte = fonte
        self._token = token

    def coletar(self, cliente: httpx.Client, agora: datetime) -> list[Partida]:
        if not self._token or not self._token.get_secret_value():
            raise ErroColeta("FOOTBALL_DATA_TOKEN não configurado")

        hoje = agora.astimezone(FUSO).date()
        resposta = baixar(
            cliente,
            self.fonte.url,
            cabecalhos={"X-Auth-Token": self._token.get_secret_value()},
            competitions=",".join(self.fonte.competicoes),
            dateFrom=(hoje - timedelta(days=2)).isoformat(),
            # dateTo é EXCLUSIVO (confirmado na API em 10/11/2026). Pedimos até
            # depois de amanhã para incluir jogos de hoje à noite em Brasília,
            # que já caem no dia seguinte em UTC.
            dateTo=(hoje + timedelta(days=2)).isoformat(),
        )
        if resposta.status_code != 200:
            raise ErroColeta(ERROS.get(resposta.status_code, f"HTTP {resposta.status_code}"))

        try:
            jogos = resposta.json()["matches"]
            return [p for j in jogos if (p := self._partida(j, hoje)) is not None]
        except KeyError, TypeError, ValueError:
            raise ErroColeta("formato inesperado") from None

    def _partida(self, jogo: dict, hoje: date) -> Partida | None:
        inicio = datetime.fromisoformat(jogo["utcDate"].replace("Z", "+00:00"))
        dia = inicio.astimezone(FUSO).date()
        status = jogo["status"]
        if dia == hoje:
            momento = "hoje"
        elif dia == hoje - timedelta(days=1) and status not in FORA_DE_ONTEM:
            momento = "ontem"
        else:
            return None

        placar = jogo["score"]["fullTime"]
        encerrado = status in ENCERRADO
        return Partida(
            id=jogo["id"],
            competicao=jogo["competition"]["code"],
            nome_competicao=jogo["competition"]["name"],
            mandante=jogo["homeTeam"]["shortName"] or jogo["homeTeam"]["name"],
            visitante=jogo["awayTeam"]["shortName"] or jogo["awayTeam"]["name"],
            inicio=inicio,
            status=status,
            momento=momento,
            gols_mandante=placar["home"] if encerrado else None,
            gols_visitante=placar["away"] if encerrado else None,
        )
