"""Interface dos coletores e execução de várias fontes com falha isolada."""

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Protocol

import httpx
from pydantic import SecretStr

from jornal_das_seis.fontes import Fonte
from jornal_das_seis.modelos import Indicador, Item, Partida

JANELA_PADRAO = timedelta(hours=36)  # D-015: até existir o estado (Etapa 5)


class ErroColeta(Exception):
    """Falha esperada de uma fonte (HTTP, feed inválido, resposta inesperada)."""


class Coletor(Protocol):
    fonte: Fonte

    def coletar(
        self, cliente: httpx.Client, agora: datetime
    ) -> list[Item] | list[Indicador] | list[Partida]:
        """Busca a fonte e devolve dados normalizados, ou levanta ErroColeta."""
        ...


@dataclass(frozen=True)
class Falha:
    fonte: str
    erro: str


@dataclass
class ResultadoColeta:
    itens: list[Item] = field(default_factory=list)
    indicadores: list[Indicador] = field(default_factory=list)
    partidas: list[Partida] = field(default_factory=list)
    falhas: list[Falha] = field(default_factory=list)


def criar_coletor(
    fonte: Fonte,
    janela: timedelta = JANELA_PADRAO,
    token_futebol: SecretStr | None = None,
) -> Coletor:
    # Import local: cada coletor importa base.py, e isso evita import circular.
    from jornal_das_seis.coletores.bcb import ColetorBCB
    from jornal_das_seis.coletores.futebol import ColetorFutebol
    from jornal_das_seis.coletores.hackernews import ColetorHackerNews
    from jornal_das_seis.coletores.rss import ColetorRSS
    from jornal_das_seis.coletores.senado import ColetorSenadoVotacoes

    if fonte.tipo == "rss":
        return ColetorRSS(fonte, janela)
    if fonte.tipo == "hackernews":
        return ColetorHackerNews(fonte)
    if fonte.tipo == "senado_votacoes":
        return ColetorSenadoVotacoes(fonte)
    if fonte.tipo == "football_data":
        return ColetorFutebol(fonte, token_futebol)
    return ColetorBCB(fonte)


def coletar_todas(
    fontes: list[Fonte],
    cliente: httpx.Client,
    agora: datetime,
    janela: timedelta = JANELA_PADRAO,
    publico: bool = False,
    token_futebol: SecretStr | None = None,
) -> ResultadoColeta:
    """`publico=True` (GitHub Actions): falhas de fontes privadas aparecem só
    pelo rótulo ("cidade 1"), nunca pelo nome."""
    resultado = ResultadoColeta()
    for fonte in fontes:
        nome = fonte.rotulo_publico if publico else fonte.nome
        try:
            dados = criar_coletor(fonte, janela, token_futebol).coletar(cliente, agora)
        except ErroColeta as erro:
            resultado.falhas.append(Falha(nome, str(erro)))
            continue
        except Exception as erro:  # falha isolada: qualquer outro erro também não derruba
            resultado.falhas.append(Falha(nome, type(erro).__name__))
            continue
        for dado in dados:
            if isinstance(dado, Indicador):
                resultado.indicadores.append(dado)
            elif isinstance(dado, Partida):
                resultado.partidas.append(dado)
            else:
                resultado.itens.append(dado)
    return resultado
