"""Filtro de promoções (D-026, ampliado em 13/11): tira da edição posts de ofertas.

Regra deliberadamente conservadora, para não derrubar notícia legítima sobre
preços ("Governo anuncia desconto na conta de luz", "Procon alerta para
promoções falsas na Black Friday", "Ações da Amazon despencam 10%"):
- "cupom" no título já basta;
- as expressões "em oferta" / "em promoção" bastam;
- palavra de promoção + nome de uma loja;
- link numa seção de ofertas do site (ex.: /achados/ do Tecnoblog);
- desconto em inglês no título: "$40 off", "25% off" (15/11).
"""

import re
from urllib.parse import urlsplit

from jornal_das_seis.deduplicacao import normalizar_titulo
from jornal_das_seis.modelos import Item

RADICAIS_PROMOCAO = ("promoc", "ofert", "descont")
# Só no singular: "golpes em promoções falsas" (Procon) é notícia, não oferta.
EXPRESSOES = ("em oferta", "em promocao")
SECOES_DE_OFERTAS = (
    "achados",
    "ofertas",
    "promocoes",
    "deals",
    "cupons",
    "gift-guides-seasonal-sales",  # guias de compra do Tom's Hardware (14/11)
)
# Desconto em inglês, no título cru (a normalização tira "$" e "%"): "$40 off", "25% off"
DESCONTO_EM_INGLES = re.compile(r"(\$\s?\d[\d.,]*|\d+(?:[.,]\d+)?\s?%)\s+off\b")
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


def _secao_de_ofertas(link: str) -> bool:
    partes = [p.lower() for p in urlsplit(link).path.split("/") if p]
    return any(p in SECOES_DE_OFERTAS for p in partes)


def eh_promocao(titulo: str, link: str = "") -> bool:
    texto = normalizar_titulo(titulo)
    palavras = texto.split()
    if any(p.startswith("cupo") for p in palavras):  # cupom, cupons
        return True
    if any(f" {e} " in f" {texto} " for e in EXPRESSOES):
        return True
    if link and _secao_de_ofertas(link):
        return True
    if DESCONTO_EM_INGLES.search(titulo.lower()):
        return True
    tem_promocao = any(p.startswith(RADICAIS_PROMOCAO) for p in palavras)
    tem_loja = any(f" {loja} " in f" {texto} " for loja in LOJAS)
    return tem_promocao and tem_loja


def remover_promocoes(itens: list[Item]) -> list[Item]:
    return [i for i in itens if not eh_promocao(i.titulo, str(i.link))]
