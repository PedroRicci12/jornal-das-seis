"""Deduplicação por link canônico ou título normalizado (D-024)."""

from datetime import date

from jornal_das_seis.coletores.normalizacao import gerar_id
from jornal_das_seis.deduplicacao import deduplicar, normalizar_titulo
from jornal_das_seis.estado import Estado
from jornal_das_seis.modelos import Item, Secao


def _item(link: str, titulo: str, fonte: str = "Agência Brasil") -> Item:
    return Item(
        id=gerar_id(link),
        secao=Secao.BRASIL,
        fonte=fonte,
        titulo=titulo,
        link=link,
        trecho="",
    )


def test_normalizar_titulo_ignora_caixa_acentos_e_pontuacao():
    assert normalizar_titulo("Senado APROVA projeto: é lei!") == "senado aprova projeto e lei"
    assert normalizar_titulo("  Senado   aprova projeto — é lei ") == "senado aprova projeto e lei"


def test_mesmo_link_com_rastreadores_diferentes():
    a = _item("https://x.example/n?utm_source=rss", "Título A")
    b = _item("https://x.example/n?at_medium=RSS", "Título A diferente")
    assert deduplicar([a, b], Estado()) == [a]


def test_mesmo_titulo_em_duas_fontes_fica_a_primeira():
    a = _item("https://agenciabrasil.example/1", "Senado aprova reforma", "Agência Brasil")
    b = _item("https://senado.example/2", "Senado aprova reforma!", "Agência Senado")
    assert deduplicar([a, b], Estado()) == [a]


def test_titulos_parecidos_mas_diferentes_continuam():
    a = _item("https://x.example/1", "Senado aprova reforma tributária")
    b = _item("https://x.example/2", "Câmara aprova reforma tributária")
    assert deduplicar([a, b], Estado()) == [a, b]


def test_item_ja_enviado_ontem_sai():
    a = _item("https://x.example/1", "Já foi")
    b = _item("https://x.example/2", "Novo")
    estado = Estado()
    estado.registrar([a], date(2026, 11, 10))
    assert deduplicar([a, b], estado) == [b]
