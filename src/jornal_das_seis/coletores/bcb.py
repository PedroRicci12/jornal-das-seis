"""Indicadores do Banco Central (API SGS, licença ODbL).

Única origem permitida para números de economia: nada de valor vem de notícia
ou de LLM.

Pedimos um intervalo até HOJE e usamos o último valor com data até hoje.
Motivo (visto em 10/11/2026): a série 432 (Selic meta) vem preenchida com datas
futuras, até a próxima reunião do Copom; `ultimos/1` devolvia uma data de dezembro.
"""

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from jornal_das_seis.coletores.base import ErroColeta
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.http import baixar
from jornal_das_seis.modelos import Indicador

FUSO = ZoneInfo("America/Sao_Paulo")
# Larga o bastante para séries mensais (o IPCA sai com ~40 dias de defasagem).
JANELA_SERIE = timedelta(days=90)


class ColetorBCB:
    def __init__(self, fonte: Fonte) -> None:
        self.fonte = fonte

    def coletar(self, cliente: httpx.Client, agora: datetime) -> list[Indicador]:
        hoje = agora.astimezone(FUSO).date()
        resposta = baixar(
            cliente,
            self.fonte.url,
            formato="json",
            dataInicial=(hoje - JANELA_SERIE).strftime("%d/%m/%Y"),
            dataFinal=hoje.strftime("%d/%m/%Y"),
        )
        if resposta.status_code != 200:
            raise ErroColeta(f"HTTP {resposta.status_code}")
        dados = resposta.json()
        if not dados:
            raise ErroColeta("sem dados")
        try:
            pontos = [(datetime.strptime(p["data"], "%d/%m/%Y").date(), p["valor"]) for p in dados]
        except KeyError, TypeError, ValueError:
            raise ErroColeta("formato inesperado") from None
        validos = [(d, v) for d, v in pontos if d <= hoje]
        if not validos:
            raise ErroColeta("sem dados até hoje")
        data, valor_bruto = max(validos)
        valor = _numero(valor_bruto)
        # D-046: primeiro valor desde a segunda-feira (hoje - 6 no domingo), da mesma
        # resposta: nenhuma requisição a mais.
        da_semana = [(d, v) for d, v in validos if d >= hoje - timedelta(days=6)]
        inicio = min(da_semana) if da_semana else None
        return [
            Indicador(
                nome=self.fonte.nome,
                valor=valor,
                unidade=self.fonte.unidade or "",
                data_referencia=data,
                fonte="Banco Central do Brasil (SGS)",
                link=self.fonte.url,
                mensal=self.fonte.mensal,
                inicio_semana=inicio[0] if inicio else None,
                valor_inicio_semana=_numero(inicio[1]) if inicio else None,
            )
        ]


def _numero(bruto: object) -> float:
    try:
        return float(str(bruto).replace(",", "."))
    except ValueError:
        raise ErroColeta("formato inesperado") from None
