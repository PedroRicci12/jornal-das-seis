"""Seleção de até N itens por seção (D-022: 3), em rodízio entre fontes.

Dentro de cada fonte, do mais recente para o mais antigo. O rodízio impede que
uma fonte que publica muito ocupe a seção inteira.
"""

import re
from collections import defaultdict
from datetime import UTC, datetime

from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.modelos_ia import selecionar_modelos

ITENS_POR_SECAO = 3
# D-047: o Ibovespa entra por notícia (o BCB não publica mais a série). Na
# Economia, a notícia de bolsa mais recente ocupa a primeira vaga.
# "Bolsa Família" e "bolsa de estudos" não são o mercado de ações.
NOTICIA_DE_BOLSA = re.compile(
    r"\bibovespa\b|\bbolsa\b(?!\s*-?\s*fam[ií]lia|\s+de\s+estudos?)", re.IGNORECASE
)
_SEM_DATA = datetime.min.replace(tzinfo=UTC)


def selecionar(itens: list[Item], por_secao: int = ITENS_POR_SECAO) -> list[Item]:
    # secao -> fonte -> itens, preservando a ordem em que as fontes apareceram
    por_fonte: dict[Secao, dict[str, list[Item]]] = defaultdict(dict)
    for item in itens:
        por_fonte[item.secao].setdefault(item.fonte, []).append(item)

    escolhidos: list[Item] = []
    for secao in Secao:  # ordem fixa das seções
        if secao == Secao.ALERTA:  # D-045: alerta não tem limite de vagas
            escolhidos.extend(item for lista in por_fonte.get(secao, {}).values() for item in lista)
            continue
        if secao == Secao.MODELOS_IA:  # D-049: vagas e ordem próprias
            da_secao = [i for lista in por_fonte.get(secao, {}).values() for i in lista]
            escolhidos.extend(selecionar_modelos(da_secao))
            continue
        filas = [
            sorted(lista, key=lambda i: i.publicado_em or _SEM_DATA, reverse=True)
            for lista in por_fonte.get(secao, {}).values()
        ]
        da_secao: list[Item] = []
        if secao == Secao.ECONOMIA:
            bolsa = [i for fila in filas for i in fila if NOTICIA_DE_BOLSA.search(i.titulo)]
            if bolsa and por_secao > 0:
                primeira = max(bolsa, key=lambda i: i.publicado_em or _SEM_DATA)
                da_secao.append(primeira)
                for fila in filas:
                    if primeira in fila:
                        fila.remove(primeira)
        while len(da_secao) < por_secao and any(filas):
            for fila in filas:
                if fila and len(da_secao) < por_secao:
                    da_secao.append(fila.pop(0))
        escolhidos.extend(da_secao)
    return escolhidos
