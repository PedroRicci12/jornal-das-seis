"""Votações do Senado Federal (Dados Abertos, endpoint /votacao).

O endpoint antigo /plenario/lista/votacao foi desativado (o próprio XML dele
indica /dadosabertos/votacao como substituto). Uma requisição cobre ontem e
hoje. Não usamos a lista nominal de votos nem o código de resultado
(`resultadoVotacao`), cujo significado não está documentado.
"""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from jornal_das_seis.coletores.base import ErroColeta
from jornal_das_seis.coletores.normalizacao import cortar, id_de_chave, limpar_html
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.http import baixar
from jornal_das_seis.modelos import Item

FUSO = ZoneInfo("America/Sao_Paulo")
PAGINA_MATERIA = "https://www25.senado.leg.br/web/atividade/materias/-/materia/{}"


class ColetorSenadoVotacoes:
    def __init__(self, fonte: Fonte) -> None:
        self.fonte = fonte

    def coletar(self, cliente: httpx.Client, agora: datetime) -> list[Item]:
        hoje = agora.astimezone(FUSO).date()
        resposta = baixar(
            cliente,
            self.fonte.url,
            dataInicio=(hoje - timedelta(days=1)).isoformat(),
            dataFim=hoje.isoformat(),
        )
        if resposta.status_code != 200:
            raise ErroColeta(f"HTTP {resposta.status_code}")
        dados = resposta.json()
        if not isinstance(dados, list):
            raise ErroColeta("formato inesperado")

        itens = []
        for votacao in dados[: self.fonte.max_itens]:
            try:
                codigo = votacao["codigoSessaoVotacao"]
                titulo = f"{votacao['identificacao']}: {votacao['descricaoVotacao']}"
                link = PAGINA_MATERIA.format(votacao["codigoMateria"])
                data = datetime.fromisoformat(votacao["dataSessao"]).replace(tzinfo=FUSO)
            except KeyError, TypeError, ValueError:
                raise ErroColeta("formato inesperado") from None
            trecho = ""
            if self.fonte.modo == "resumo":
                trecho = cortar(limpar_html(votacao.get("ementa") or ""))
            itens.append(
                Item(
                    id=id_de_chave(f"senado:votacao:{codigo}"),
                    secao=self.fonte.secao,
                    fonte=self.fonte.nome,
                    titulo=limpar_html(titulo),
                    link=link,
                    trecho=trecho,
                    publicado_em=data.astimezone(UTC),
                    modo=self.fonte.modo,
                    idioma=self.fonte.idioma,
                )
            )
        return itens
