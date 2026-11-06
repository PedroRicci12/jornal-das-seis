from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.resumidor import Resumidor, ResumidorSemResumo


def _item(n: int) -> Item:
    return Item(
        id=f"id-{n}",
        secao=Secao.IA,
        fonte="Fonte",
        titulo=f"Notícia {n}",
        link=f"https://exemplo.com/{n}",
        trecho=f"Trecho original {n}.",
    )


def test_sem_resumo_usa_o_trecho_da_fonte_e_marca():
    resumos = ResumidorSemResumo().resumir([_item(1), _item(2)])

    assert [r.item_id for r in resumos] == ["id-1", "id-2"]
    assert [r.texto for r in resumos] == ["Trecho original 1.", "Trecho original 2."]
    assert all(r.com_resumo is False for r in resumos)


def test_sem_resumo_cumpre_a_interface():
    assert isinstance(ResumidorSemResumo(), Resumidor)
