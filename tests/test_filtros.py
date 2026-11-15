"""Filtro de promoções (D-026). Títulos sintéticos inspirados nos que apareceram em 11/11."""

import pytest

from jornal_das_seis.filtros import eh_promocao, remover_promocoes
from jornal_das_seis.modelos import Item, Secao


@pytest.mark.parametrize(
    "titulo",
    [
        "Upgrade no setup: mouses gamer sem fio em promoção na Amazon",
        "Hora de montar seu setup: selecionamos monitores em PROMOÇÃO na Amazon",
        "Promoção 11.11 da Nuuvem: jogos de PC em oferta com até 91% de desconto",
        "Use este cupom e economize no fone de ouvido",
        "Ofertas do Mercado Livre: notebooks com desconto",
    ],
)
def test_promocoes_sao_reconhecidas(titulo):
    assert eh_promocao(titulo)


@pytest.mark.parametrize(
    "titulo",
    [
        "Governo anuncia desconto de 10% na conta de luz para famílias de baixa renda",
        "Procon alerta para golpes em promoções falsas na Black Friday",
        "Amazon anuncia novo data center no Brasil",
        "Senado aprova oferta pública de ações de estatal",
    ],
)
def test_noticias_legitimas_passam(titulo):
    assert not eh_promocao(titulo)


def test_remover_promocoes_mantem_a_ordem():
    def item(n, titulo):
        return Item(
            id=str(n),
            secao=Secao.TECNOLOGIA,
            fonte="F",
            titulo=titulo,
            link=f"https://x.example/{n}",
            trecho="",
        )

    itens = [item(1, "Notícia boa"), item(2, "Cupom de desconto na Amazon"), item(3, "Outra boa")]
    assert [i.id for i in remover_promocoes(itens)] == ["1", "3"]


# --- ampliação de 13/11: casos reais que passaram --------------------------------


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        ("Jogos de Luta para PlayStation em oferta de Black Friday", "https://x.example/games/1"),
        (
            "Black November: Notebook despenca 46% na loja",
            "https://tecnoblog.net/achados/notebook/",
        ),
        ("Fones com preço baixo", "https://x.example/ofertas/fones"),
        ("Smartwatch barato hoje", "https://x.example/deals/watch"),
        (  # caso real de 14/11: guia de compras do Tom's Hardware
            "Keyboards and keyboard accessories under $100 — budget-friendly gifts",
            "https://www.tomshardware.com/gift-guides-seasonal-sales/keyboards-under-usd100",
        ),
    ],
)
def test_promocoes_pela_expressao_ou_pela_secao_do_link(titulo, link):
    assert eh_promocao(titulo, link)


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        ("Procon alerta para golpes em promoções falsas na Black Friday", "https://x.example/n/1"),
        ("Ações da Amazon despencam 10% após balanço", "https://x.example/mercados/amazon"),
        ("Senado aprova oferta pública de ações de estatal", "https://x.example/politica/2"),
        ("Novo processador chega ao mercado", "https://www.tomshardware.com/pc-components/cpus/x"),
    ],
)
def test_noticias_legitimas_continuam_passando(titulo, link):
    assert not eh_promocao(titulo, link)


# --- 15/11: desconto em inglês ("$40 off", "25% off") -----------------------------


@pytest.mark.parametrize(
    "titulo",
    [
        "Samsung's 1TB 990 SSD drops to 19 cents per GB — grab it for $40 off",
        "This 4K monitor is 25% off today",
        "Save $1,200 off a gaming laptop",
    ],
)
def test_desconto_em_ingles_e_promocao(titulo):
    assert eh_promocao(titulo, "https://www.tomshardware.com/pc-components/x")


@pytest.mark.parametrize(
    "titulo",
    [
        "Intel cuts prices of its CPUs",
        "Stocks fall 10% after earnings",
        "Dell lays off 5% of staff",
    ],
)
def test_noticias_em_ingles_com_numeros_passam(titulo):
    assert not eh_promocao(titulo, "https://x.example/news/1")
