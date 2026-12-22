"""O texto abaixo do título precisa acrescentar algo (D-048, edição de 22/12)."""

import json
from datetime import date
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from jornal_das_seis.estado import Estado
from jornal_das_seis.modelos import Item, Resumo, Secao
from jornal_das_seis.montagem import montar_blocos, repete_o_titulo
from jornal_das_seis.resumidor import ResumidorSemResumo, trecho_direto
from jornal_das_seis.resumidores.gemini import ResumidorGemini

HOJE = date(2026, 12, 22)
AMOSTRA = json.loads(Path("avaliacao/amostra_v2.json").read_text(encoding="utf-8"))["itens"]
CURTO = "Cinco conjuntos de bombas vão transferir água do Tietê para o Pinheiros"


def _item(trecho=CURTO, modo="resumo", idioma="pt", **campos):
    dados = {
        "id": "id1",
        "secao": Secao.SAO_PAULO,
        "fonte": "Agência X",
        "titulo": "Governo amplia controle de cheias",
        "link": "https://x.example/1",
    }
    return Item(**(dados | campos), trecho=trecho, modo=modo, idioma=idioma)


def _da_amostra(d):
    return _item(d["trecho"], id=d["id"], titulo=d["titulo"], link=d["link"])


def test_na_edicao_de_22_12_os_repetidos_caem_de_5_para_1():
    antes = [d for d in AMOSTRA if repete_o_titulo(d["resumo_v1"], d["titulo"])]
    depois = [
        d
        for d in AMOSTRA
        if repete_o_titulo(trecho_direto(_da_amostra(d)) or d["resumo_v1"], d["titulo"])
    ]
    assert (len(AMOSTRA), len(antes), len(depois)) == (10, 5, 1)


def test_limite_do_trecho_direto():
    assert trecho_direto(_item("a" * 150)) == "a" * 150
    assert trecho_direto(_item("a" * 151)) is None


@pytest.mark.parametrize(
    "item",
    [
        _item("Short caption in English", idioma="en"),
        _item("Texto cortado pela própria fonte…"),
        _item("Texto cortado pela própria fonte..."),
        _item(""),
        _item("Trecho de fonte só título", modo="titulo"),  # D-010
    ],
)
def test_o_que_nao_vai_direto(item):
    assert trecho_direto(item) is None


def test_trecho_curto_nao_vai_ao_gemini():
    pedidos = []
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: pedidos.append(r)))
    resumidor = ResumidorGemini(SecretStr("chave-ficticia"), cliente)
    [resumo] = resumidor.resumir([_item()])
    assert pedidos == []
    assert (resumo.texto, resumo.direto, resumo.com_resumo) == (CURTO, True, False)
    assert (resumidor.metricas.diretos, resumidor.metricas.sem_resumo) == (1, 0)


def test_sem_cota_o_trecho_curto_tambem_vai_direto():
    curto, longo = ResumidorSemResumo().resumir([_item(), _item("a" * 151, id="id2")])
    assert (curto.direto, longo.direto) == (True, False)


def test_edicao_mostra_o_trecho_direto_sem_a_marca():
    direto = Resumo(item_id="id1", texto=CURTO, com_resumo=False, direto=True)
    texto = montar_blocos(HOJE, [_item()], {"id1": direto}, [], [], [])[-1].texto
    assert CURTO in texto
    assert "sem resumo" not in texto


def test_na_semana_o_item_direto_entra_pelo_titulo():
    estado = Estado()
    direto = Resumo(item_id="id1", texto=CURTO, com_resumo=False, direto=True)
    estado.registrar_semana([_item()], HOJE, {"id1": direto})
    assert estado.semana[0].resumido is False  # `_frase` usa o título
