"""Deduplicação por link canônico OU título normalizado (D-024).

Pega a mesma notícia em duas fontes (Agência Brasil e Agência Senado) e a
mesma notícia de ontem. Não pega títulos apenas parecidos: isso exigiria
comparação aproximada, com risco de juntar notícias diferentes.
"""

import re
import unicodedata
from typing import TYPE_CHECKING

from jornal_das_seis.coletores.normalizacao import id_de_chave
from jornal_das_seis.modelos import Item

if TYPE_CHECKING:
    from jornal_das_seis.estado import Estado


def normalizar_titulo(titulo: str) -> str:
    """Minúsculas, sem acentos, sem pontuação, espaços únicos."""
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFKD", titulo) if not unicodedata.combining(c)
    )
    so_palavras = re.sub(r"[^\w\s]", " ", sem_acento.lower())
    return re.sub(r"\s+", " ", so_palavras).strip()


def hash_titulo(titulo: str) -> str:
    return id_de_chave(f"titulo:{normalizar_titulo(titulo)}")


def deduplicar(itens: list[Item], estado: Estado) -> list[Item]:
    """Tira o que já foi enviado e o repetido dentro da edição.
    Fica a primeira ocorrência, na ordem em que os itens chegaram."""
    vistos_links: set[str] = set()
    vistos_titulos: set[str] = set()
    unicos = []
    for item in itens:
        titulo = hash_titulo(item.titulo)
        if estado.ja_enviado(item) or item.id in vistos_links or titulo in vistos_titulos:
            continue
        vistos_links.add(item.id)
        vistos_titulos.add(titulo)
        unicos.append(item)
    return unicos
