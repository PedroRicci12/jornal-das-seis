"""Relatório legível de uma coleta, para inspeção local (comando `coletar`)."""

from itertools import groupby
from zoneinfo import ZoneInfo

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.modelos import Partida

FUSO = ZoneInfo("America/Sao_Paulo")


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


STATUS_PT = {
    "POSTPONED": "adiado",
    "CANCELLED": "cancelado",
    "SUSPENDED": "suspenso",
    "IN_PLAY": "em andamento",
    "PAUSED": "intervalo",
    "AWARDED": "resultado definido fora de campo",
}


def _linha_partida(p: Partida) -> str:
    hora = p.inicio.astimezone(FUSO).strftime("%H:%M")
    prefixo = "Ontem" if p.momento == "ontem" else f"Hoje {hora}"
    if p.gols_mandante is not None and p.gols_visitante is not None:
        jogo = f"{p.mandante} {p.gols_mandante} x {p.gols_visitante} {p.visitante}"
    else:
        jogo = f"{p.mandante} x {p.visitante}"  # sem placar: nunca "0 x 0"
    extra = STATUS_PT.get(p.status)
    return f"{prefixo}: {jogo}" + (f" ({extra})" if extra else "")


def formatar_coleta(resultado: ResultadoColeta) -> str:
    linhas = []
    itens = sorted(resultado.itens, key=lambda i: list(type(i.secao)).index(i.secao))
    for secao, grupo in groupby(itens, key=lambda i: i.secao):
        linhas.append(f"\n## {secao.value}")
        for item in grupo:
            quando = (
                item.publicado_em.astimezone(FUSO).strftime("%d/%m %H:%M")
                if item.publicado_em
                else "sem data"
            )
            linhas.append(f"- {item.titulo} [{item.modo}, {item.idioma}]")
            linhas.append(f"  {item.fonte} · {quando} · {item.link}")

    if resultado.indicadores:
        linhas.append("\n## indicadores (BCB)")
        for ind in resultado.indicadores:
            valor = f"{ind.valor:.2f}".replace(".", ",")
            data = ind.data_referencia.strftime("%d/%m/%Y")
            linhas.append(f"- {ind.nome}: {valor} {ind.unidade} ({data})")

    if resultado.partidas:
        linhas.append("\n## futebol")
        partidas = sorted(resultado.partidas, key=lambda p: (p.nome_competicao, p.inicio))
        for competicao, grupo in groupby(partidas, key=lambda p: p.nome_competicao):
            linhas.append(f"### {competicao}")
            linhas.extend(f"- {_linha_partida(p)}" for p in grupo)

    if resultado.falhas:
        linhas.append("\n## falhas")
        linhas.extend(f"- {f.fonte}: {f.erro}" for f in resultado.falhas)

    resumo = ", ".join(
        [
            _plural(len(resultado.itens), "item", "itens"),
            _plural(len(resultado.indicadores), "indicador", "indicadores"),
            _plural(len(resultado.partidas), "partida", "partidas"),
            _plural(len(resultado.falhas), "falha", "falhas"),
        ]
    )
    linhas.append(f"\n{resumo}")
    return "\n".join(linhas).lstrip("\n") + "\n"
