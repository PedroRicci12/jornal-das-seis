"""Promoções (D-026, ampliado em 13/11 e 15/11; D-042 em 22/11).

D-042: promoção válida no Brasil (preço em R$ ou loja que vende aqui) vai para a
seção "Ofertas"; promoção estrangeira ($, US$, £, €, ofertas em inglês) ou sem
nenhum sinal sai da edição. Notícia sobre preço continua notícia.

Regra deliberadamente conservadora, para não derrubar notícia legítima sobre
preços ("Governo anuncia desconto na conta de luz", "Procon alerta para
promoções falsas na Black Friday", "Ações da Amazon despencam 10%"):
- "cupom" no título já basta;
- as expressões "em oferta" / "em promoção" bastam;
- palavra de promoção + nome de uma loja;
- link numa seção de ofertas do site (ex.: /achados/ do Tecnoblog);
- desconto em inglês no título: "$40 off", "25% off" (15/11);
- sinal de oferta em inglês com preço estrangeiro ou loja (22/11);
- preço em R$ + nome de uma loja (22/11);
- "discounted", "price cut" etc. e preço em USD no link ("usd50") (23/11);
- "grab"/"snag" e "N-percent-off" no link (24/11);
- sinal de oferta em inglês no título + desconto no link, mesmo sem preço (25/11);
- Black Friday: com sinal em inglês é estrangeira; "ofertas da Black Friday" é
  brasileira mesmo sem loja (27/11);
- Cyber Monday conta como Black Friday, e preço de produto em moeda estrangeira com
  essas datas já é estrangeira, mesmo sem palavra de oferta (29/11);
- título em inglês "Best … deals" é lista de ofertas estrangeira (01/12).
"""

import re
from typing import Literal
from urllib.parse import urlsplit

from jornal_das_seis.deduplicacao import normalizar_titulo
from jornal_das_seis.modelos import Item, Secao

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
# Seções de oferta de sites estrangeiros: promoção que não vale no Brasil (D-042)
SECOES_ESTRANGEIRAS = ("deals", "gift-guides-seasonal-sales")
# Desconto em inglês, no título cru (a normalização tira "$" e "%"): "$40 off", "25% off"
DESCONTO_EM_INGLES = re.compile(r"(\$\s?\d[\d.,]*|\d+(?:[.,]\d+)?\s?%)\s+off\b")
# D-042: preço em reais x preço em moeda estrangeira ("R$" não conta como "$").
PRECO_REAIS = re.compile(r"R\$\s?\d")
PRECO_ESTRANGEIRO = re.compile(r"(?<![A-Za-z])(?:US\$|\$|£|€)\s?\d")
SINAIS_EM_INGLES = re.compile(
    r"\b(?:deals?|offer|drops? (?:to|by)|sale|save|off"
    r"|discount(?:s|ed)?|price cut|lowest price|cheapest|grab|snag)\b",
    re.IGNORECASE,
)
# 23/11: o Tom's Hardware escreve "$50" como "usd50" no link ("discounted-by-usd50").
PRECO_USD_NO_LINK = re.compile(r"(?:^|[-/])usd\d")
# 24/11: o desconto às vezes só aparece no link ("router-is-55-percent-off").
DESCONTO_NO_LINK = re.compile(r"\d+-percent-off\b|usd\d+-off\b")
# 27/11: listas de Black Friday. Em inglês, com um sinal de oferta, são estrangeiras
# ("Best Black Friday Gaming PC Deals live"); em português, "oferta(s) da/de/na
# Black Friday" vale como brasileira mesmo sem loja (escolha do dono). O texto
# normalizado não tem acento nem pontuação.
# 29/11: Cyber Monday também conta, e basta um preço de produto em moeda
# estrangeira ("is just $799 this Black Friday"). Valor de mercado ("$11.8
# billion") não é preço de produto: o número inteiro é lido antes de olhar a escala.
DATAS_DE_OFERTA = re.compile(r"\b(?:black\s+(?:friday|week)|cyber\s+monday)\b", re.IGNORECASE)
PRECO_DE_PRODUTO = re.compile(
    r"(?<![A-Za-z])(?:US\$|\$|£|€)\s?\d[\d.,]*(?![\d.,])(?!\s*(?:billion|million|bn|mn)\b)",
    re.IGNORECASE,
)
# 01/12: "Best USB charger and power bank deals 2026" é o formato das listas de
# ofertas do Tom's Hardware. Título em português não começa com "Best".
LISTA_DE_OFERTAS_EN = re.compile(r"^\s*(?:the\s+)?best\b.*\bdeals?\b", re.IGNORECASE)
OFERTAS_BLACK_FRIDAY = re.compile(
    r"\bofertas? (?:da|de|do|na|no) (?:black (?:friday|week)|cyber monday)\b"
)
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

Classe = Literal["noticia", "brasil", "estrangeira", "sem_sinal"]


def _partes_do_link(link: str) -> list[str]:
    return [p.lower() for p in urlsplit(link).path.split("/") if p]


def _promocao_em_portugues(texto: str, link: str, tem_loja: bool) -> bool:
    """As regras de D-026/D-034 (título já normalizado)."""
    palavras = texto.split()
    if any(p.startswith("cupo") for p in palavras):  # cupom, cupons
        return True
    if any(f" {e} " in f" {texto} " for e in EXPRESSOES):
        return True
    if link and any(p in SECOES_DE_OFERTAS for p in _partes_do_link(link)):
        return True
    tem_promocao = any(p.startswith(RADICAIS_PROMOCAO) for p in palavras)
    return tem_promocao and tem_loja


def classificar_promocao(titulo: str, link: str = "") -> Classe:
    texto = normalizar_titulo(titulo)
    tem_loja = any(f" {loja} " in f" {texto} " for loja in LOJAS)
    caminho = urlsplit(link).path.lower() if link else ""
    preco_br = bool(PRECO_REAIS.search(titulo))
    preco_fora = bool(PRECO_ESTRANGEIRO.search(titulo) or PRECO_USD_NO_LINK.search(caminho))
    sinal_titulo = bool(SINAIS_EM_INGLES.search(titulo))
    desconto_link = bool(DESCONTO_NO_LINK.search(caminho))
    sinal_en = sinal_titulo or desconto_link
    oferta_bf = bool(OFERTAS_BLACK_FRIDAY.search(texto))
    data_oferta = bool(DATAS_DE_OFERTA.search(titulo))
    secao_fora = bool(link) and any(p in SECOES_ESTRANGEIRAS for p in _partes_do_link(link))

    promocao_estrangeira = (
        bool(DESCONTO_EM_INGLES.search(titulo.lower()))
        or (sinal_en and (preco_fora or tem_loja))
        or (preco_fora and tem_loja)
        or (sinal_titulo and desconto_link)  # 25/11: "deals … snag" + "39-percent-off"
        or (data_oferta and (sinal_titulo or bool(PRECO_DE_PRODUTO.search(titulo))))  # 27 e 29/11
        or bool(LISTA_DE_OFERTAS_EN.search(titulo))  # 01/12
        or secao_fora
    )
    promocao = (
        promocao_estrangeira
        or _promocao_em_portugues(texto, link, tem_loja)
        or (preco_br and tem_loja)
        or oferta_bf
    )
    if not promocao:
        return "noticia"
    if promocao_estrangeira or preco_fora:
        return "estrangeira"
    if preco_br or tem_loja or oferta_bf:
        return "brasil"
    return "sem_sinal"


# D-045 (16/12): o dono quer ser avisado de qualquer oferta brasileira do CONSOLE
# Switch 2. Jogos e acessórios para o Switch 2 continuam em Ofertas.
SWITCH_2 = re.compile(r"\bswitch\s*2\b", re.IGNORECASE)
NAO_E_O_CONSOLE = re.compile(
    r"\b(?:jogos?|games?|controles?|joy-?cons?|pro controller|cart[aã]o|cart[oõ]es|capas?|cases?"
    r"|pel[ií]culas?|acess[oó]rios?|amiibos?)\b",
    re.IGNORECASE,
)


def eh_oferta_switch2(titulo: str) -> bool:
    """Só para títulos já classificados como oferta brasileira."""
    return bool(SWITCH_2.search(titulo)) and not NAO_E_O_CONSOLE.search(titulo)


def eh_promocao(titulo: str, link: str = "") -> bool:
    return classificar_promocao(titulo, link) != "noticia"


def tratar_promocoes(itens: list[Item]) -> list[Item]:
    """Notícia passa igual; promoção brasileira vira "Ofertas" (só título, nunca vai
    ao LLM, D-010); promoção estrangeira ou sem sinal sai."""
    resultado: list[Item] = []
    for item in itens:
        classe = classificar_promocao(item.titulo, str(item.link))
        if classe == "noticia":
            resultado.append(item)
        elif classe == "brasil":
            secao = Secao.ALERTA if eh_oferta_switch2(item.titulo) else Secao.OFERTAS
            resultado.append(item.model_copy(update={"secao": secao, "modo": "titulo"}))
    return resultado
