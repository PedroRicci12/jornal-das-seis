from pathlib import Path

import pytest

from jornal_das_seis.fontes import Fonte, carregar_fontes
from jornal_das_seis.modelos import Indicador, Item, Secao

RAIZ = Path(__file__).parent.parent


def test_fontes_do_projeto_carregam_e_sao_validas():
    fontes = carregar_fontes(RAIZ / "fontes" / "fontes.toml")
    assert fontes, "fontes.toml não pode estar vazio"
    assert {f.secao for f in fontes} >= {Secao.IA, Secao.TECNOLOGIA, Secao.ECONOMIA}
    # D-010: fontes do modo título nunca têm trecho resumido
    assert all(f.modo in ("resumo", "titulo") for f in fontes)


def test_fonte_invalida_falha_na_carga(tmp_path):
    arquivo = tmp_path / "fontes.toml"
    arquivo.write_text(
        '[[fonte]]\nsecao = "ia"\nnome = "X"\ntipo = "rss"\nurl = "https://x.com/feed"\n'
        'modo = "resumo"\nidioma = "fr"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        carregar_fontes(arquivo)


def test_secao_desconhecida_falha(tmp_path):
    arquivo = tmp_path / "fontes.toml"
    arquivo.write_text(
        '[[fonte]]\nsecao = "esportes"\nnome = "X"\ntipo = "rss"\nurl = "https://x.com/feed"\n'
        'modo = "resumo"\nidioma = "pt"\n',
        encoding="utf-8",
    )
    with pytest.raises(ValueError):
        carregar_fontes(arquivo)


def test_max_itens_tem_padrao_e_limite():
    fonte = Fonte(
        secao="ia", nome="X", tipo="rss", url="https://x.com/feed", modo="resumo", idioma="en"
    )
    assert fonte.max_itens == 10
    with pytest.raises(ValueError):
        Fonte(**{**fonte.model_dump(), "max_itens": 0})


def test_item_carrega_modo_e_idioma():
    item = Item(
        id="a",
        secao=Secao.IA,
        fonte="X",
        titulo="T",
        link="https://x.com/1",
        trecho="",
        modo="titulo",
        idioma="en",
    )
    assert item.modo == "titulo" and item.idioma == "en"


def test_indicador_e_imutavel():
    from datetime import date

    ind = Indicador(
        nome="Selic meta",
        valor=14.25,
        unidade="% a.a.",
        data_referencia=date(2026, 11, 5),
        fonte="BCB SGS 432",
        link="https://api.bcb.gov.br/dados/serie/bcdata.sgs.432",
    )
    with pytest.raises(ValueError):
        ind.valor = 1.0
