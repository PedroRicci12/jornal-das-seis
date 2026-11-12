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
