"""Verificação reprodutível de fontes candidatas (Etapa 1).

Para cada candidata: confere o robots.txt (RFC 9309), faz UMA requisição com
o User-Agent do projeto e registra status, itens e data do item mais recente.
Se o robots.txt bloqueia, o feed nem é baixado. A falha de uma fonte não
derruba as outras.
"""

import tomllib
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

import feedparser
import httpx
from pydantic import BaseModel

USER_AGENT = "JornalDasSeis/0.1 (+https://github.com/PedroRicci12/jornal-das-seis)"
TIMEOUT = 20.0


class Candidata(BaseModel):
    secao: str
    nome: str
    tipo: Literal["rss", "api"]
    url: str
    termos: str | None = None
    notas: str | None = None


class Robots(StrEnum):
    PERMITIDO = "permitido"
    BLOQUEADO = "bloqueado"
    INDISPONIVEL = "indisponível"  # 5xx ou rede: a RFC 9309 manda tratar como bloqueio


@dataclass
class Resultado:
    candidata: Candidata
    robots: Robots | None = None
    status: int | None = None
    itens: int | None = None
    mais_recente: datetime | None = None
    tipo_conteudo: str | None = None
    erro: str | None = None


def carregar_candidatas(arquivo: Path) -> list[Candidata]:
    """Lê `[[fonte]]` de um TOML. Tipo inválido levanta ValueError (Pydantic)."""
    dados = tomllib.loads(arquivo.read_text(encoding="utf-8"))
    return [Candidata(**fonte) for fonte in dados.get("fonte", [])]


def _get(cliente: httpx.Client, url: str) -> httpx.Response:
    return cliente.get(
        url, headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT, follow_redirects=True
    )


@dataclass
class _RegraRobots:
    estado: Robots | None = None  # None = decidir pelo parser
    parser: RobotFileParser | None = None
    motivo: str | None = None  # por que ficou indisponível


def _robots(cliente: httpx.Client, url: str, cache: dict[str, _RegraRobots]) -> _RegraRobots:
    """Uma requisição de robots.txt por origem (esquema + host), guardada no cache."""
    partes = urlsplit(url)
    origem = f"{partes.scheme}://{partes.netloc}"
    if origem not in cache:
        try:
            resposta = _get(cliente, f"{origem}/robots.txt")
        except httpx.HTTPError as erro:
            regra = _RegraRobots(Robots.INDISPONIVEL, motivo=f"robots.txt: {type(erro).__name__}")
        else:
            if resposta.status_code >= 500:
                motivo = f"robots.txt: HTTP {resposta.status_code}"
                regra = _RegraRobots(Robots.INDISPONIVEL, motivo=motivo)
            elif resposta.status_code >= 400:
                regra = _RegraRobots(Robots.PERMITIDO)  # RFC 9309: 4xx = sem restrições
            else:
                parser = RobotFileParser()
                parser.parse(resposta.text.splitlines())
                regra = _RegraRobots(parser=parser)
        cache[origem] = regra
    return cache[origem]


def _estado_robots(regra: _RegraRobots, url: str) -> Robots:
    if regra.estado is not None:
        return regra.estado
    assert regra.parser is not None  # noqa: S101 (invariante interna)
    return Robots.PERMITIDO if regra.parser.can_fetch(USER_AGENT, url) else Robots.BLOQUEADO


def _data_mais_recente(entradas: list) -> datetime | None:
    datas = []
    for entrada in entradas:
        t = entrada.get("published_parsed") or entrada.get("updated_parsed")
        if t:
            datas.append(datetime(*t[:6], tzinfo=UTC))
    return max(datas, default=None)


def _verificar(candidata: Candidata, cliente: httpx.Client, cache: dict) -> Resultado:
    resultado = Resultado(candidata=candidata)
    regra = _robots(cliente, candidata.url, cache)
    resultado.robots = _estado_robots(regra, candidata.url)
    if resultado.robots is not Robots.PERMITIDO:
        resultado.erro = regra.motivo
        return resultado  # coleta responsável: não baixa o que não é permitido

    resposta = _get(cliente, candidata.url)
    resultado.status = resposta.status_code
    resultado.tipo_conteudo = resposta.headers.get("content-type", "").split(";")[0] or None
    if resposta.status_code != 200 or candidata.tipo != "rss":
        return resultado

    feed = feedparser.parse(resposta.content)
    resultado.itens = len(feed.entries)
    resultado.mais_recente = _data_mais_recente(feed.entries)
    if feed.bozo and not feed.entries:
        resultado.erro = f"feed inválido ({type(feed.get('bozo_exception')).__name__})"
    return resultado


def verificar_todas(candidatas: list[Candidata], cliente: httpx.Client) -> list[Resultado]:
    cache: dict = {}
    resultados = []
    for candidata in candidatas:
        try:
            resultados.append(_verificar(candidata, cliente, cache))
        except Exception as erro:  # falha isolada: registra e segue
            resultados.append(Resultado(candidata=candidata, erro=type(erro).__name__))
    return resultados


def gerar_tabela(resultados: list[Resultado]) -> str:
    linhas = [
        "| Seção | Fonte | Tipo | robots.txt | HTTP | Itens | Mais recente (UTC) | Erro |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in resultados:
        c = r.candidata
        celulas = [
            c.secao,
            f"[{c.nome}]({c.url})",
            c.tipo,
            r.robots.value if r.robots else "-",
            str(r.status) if r.status is not None else "-",
            str(r.itens) if r.itens is not None else "-",
            r.mais_recente.strftime("%Y-%m-%d %H:%M") if r.mais_recente else "-",
            r.erro or "",
        ]
        linhas.append("| " + " | ".join(celulas) + " |")
    return "\n".join(linhas) + "\n"
