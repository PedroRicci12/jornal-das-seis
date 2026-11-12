"""Filtro de promoções (D-026): tira da edição posts de ofertas de lojas.

Regra deliberadamente conservadora, para não derrubar notícia legítima sobre
preços ("Governo anuncia desconto na conta de luz"):
- "cupom" no título já basta;
- senão, precisa de uma palavra de promoção E do nome de uma loja.
"""

from jornal_das_seis.deduplicacao import normalizar_titulo
from jornal_das_seis.modelos import Item

RADICAIS_PROMOCAO = ("promoc", "ofert", "descont")
LOJAS = (
    "amazon",
    "mercado livre",
    "shopee",
    "aliexpress",
    "magalu",
    "magazine luiza",
    "kabum",
    "nuuvem",
    "steam",
    "americanas",
    "casas bahia",
)


def eh_promocao(titulo: str) -> bool:
    texto = normalizar_titulo(titulo)
    palavras = texto.split()
    if any(p.startswith("cupo") for p in palavras):  # cupom, cupons
        return True
    tem_promocao = any(p.startswith(RADICAIS_PROMOCAO) for p in palavras)
    tem_loja = any(f" {loja} " in f" {texto} " for loja in LOJAS)
    return tem_promocao and tem_loja


def remover_promocoes(itens: list[Item]) -> list[Item]:
    return [i for i in itens if not eh_promocao(i.titulo)]
