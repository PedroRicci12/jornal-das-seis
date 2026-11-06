import pydantic
import pytest

from jornal_das_seis.modelos import Item, Secao


def _item(**mudancas):
    dados = {
        "id": "abc",
        "secao": Secao.TECNOLOGIA,
        "fonte": "Fonte Exemplo",
        "titulo": "Título",
        "link": "https://exemplo.com/noticia",
        "trecho": "Trecho do RSS.",
    }
    dados.update(mudancas)
    return Item(**dados)


def test_item_valido():
    item = _item()
    assert item.secao == "tecnologia"
    assert str(item.link) == "https://exemplo.com/noticia"
    assert item.publicado_em is None


def test_item_exige_link_valido():
    with pytest.raises(pydantic.ValidationError):
        _item(link="não é url")


def test_item_e_imutavel():
    item = _item()
    with pytest.raises(pydantic.ValidationError):
        item.titulo = "outro"
