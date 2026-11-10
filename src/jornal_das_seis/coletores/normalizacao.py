"""Normalização comum a todos os coletores: link, id, texto."""

import hashlib
import html
import re
from html.parser import HTMLParser
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

LIMITE_TRECHO = 400
# Parâmetros que só servem para rastrear a origem do clique (ex.: BBC usa at_*).
PREFIXOS_RASTREIO = ("utm_", "at_")
CHAVES_RASTREIO = {"fbclid", "gclid", "mc_cid", "mc_eid"}


def _rastreio(chave: str) -> bool:
    chave = chave.lower()
    return chave.startswith(PREFIXOS_RASTREIO) or chave in CHAVES_RASTREIO


def link_canonico(url: str) -> str:
    """Remove parâmetros de rastreamento e o fragmento (#...)."""
    partes = urlsplit(url.strip())
    query = [(k, v) for k, v in parse_qsl(partes.query) if not _rastreio(k)]
    return urlunsplit(
        (partes.scheme.lower(), partes.netloc.lower(), partes.path, urlencode(query), "")
    )


def gerar_id(url: str) -> str:
    """Id estável: o mesmo link, com ou sem rastreamento, gera o mesmo id."""
    return id_de_chave(link_canonico(url))


def id_de_chave(chave: str) -> str:
    """Id estável a partir de uma chave própria (ex.: código de uma votação),
    para quando vários itens apontam para o mesmo link."""
    return hashlib.sha256(chave.encode()).hexdigest()[:20]


class _Texto(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.partes: list[str] = []

    def handle_data(self, data: str) -> None:
        self.partes.append(data)


def limpar_html(conteudo: str) -> str:
    """Só o texto: sem tags, com entidades decodificadas e espaços normalizados."""
    parser = _Texto()
    parser.feed(conteudo)
    parser.close()
    texto = html.unescape(" ".join(parser.partes))
    return re.sub(r"\s+", " ", texto).strip()


def cortar(texto: str, limite: int = LIMITE_TRECHO) -> str:
    """Corta no fim de uma palavra e marca com reticências."""
    if len(texto) <= limite:
        return texto
    corte = texto[:limite].rsplit(" ", 1)[0].rstrip(" ,.;:")
    return corte + "…"
