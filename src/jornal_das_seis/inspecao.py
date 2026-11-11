"""Relatório legível de uma coleta, para inspeção local (comando `coletar`)."""

from itertools import groupby
from zoneinfo import ZoneInfo

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.montagem import linha_indicador, linha_partida

FUSO = ZoneInfo("America/Sao_Paulo")


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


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
        linhas.extend(f"- {linha_indicador(ind)}" for ind in resultado.indicadores)

    if resultado.partidas:
        linhas.append("\n## futebol")
        partidas = sorted(resultado.partidas, key=lambda p: (p.nome_competicao, p.inicio))
        for competicao, grupo in groupby(partidas, key=lambda p: p.nome_competicao):
            linhas.append(f"### {competicao}")
            linhas.extend(f"- {linha_partida(p)}" for p in grupo)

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
