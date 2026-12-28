"""A editoria do link decide a seção (D-050, edição de 28/12)."""

from datetime import date

import pytest

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.edicao import gerar_edicao
from jornal_das_seis.editorias import corrigir_secoes
from jornal_das_seis.estado import Estado
from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.resumidor import ResumidorSemResumo

INFOMONEY = "https://www.infomoney.com.br"
AGENCIA = "https://agenciabrasil.ebc.com.br"
CUBA = f"{INFOMONEY}/mundo/trump-anuncia-ataque-militar-contra-cuba/"


def _item(link, secao=Secao.ECONOMIA, fonte="InfoMoney", modo="titulo"):
    return Item(
        id=link[-20:], secao=secao, fonte=fonte, titulo="Título", link=link, trecho="", modo=modo
    )


@pytest.mark.parametrize(
    ("link", "origem", "destino"),
    [
        (CUBA, Secao.ECONOMIA, Secao.MUNDO),
        (f"{INFOMONEY}/politica/edinho-silva-ataque-dos-eua/", Secao.ECONOMIA, Secao.BRASIL),
        (f"{INFOMONEY}/mercados/dow-jones-futuro/", Secao.ECONOMIA, Secao.ECONOMIA),
        (f"{INFOMONEY}/onde-investir/eletricidade/", Secao.ECONOMIA, Secao.ECONOMIA),
        (f"{INFOMONEY}/business/tv-de-plasma/", Secao.ECONOMIA, Secao.ECONOMIA),
        (f"{AGENCIA}/cultura/noticia/2026-12/ebc-esclarece", Secao.JUSTICA, Secao.CULTURA),
        (f"{AGENCIA}/justica/noticia/2026-12/pf-prende", Secao.JUSTICA, Secao.JUSTICA),
        (f"{AGENCIA}/internacional/noticia/2026-12/davos", Secao.BRASIL, Secao.MUNDO),
        (f"{AGENCIA}/politica/noticia/2026-12/motta", Secao.JUSTICA, Secao.BRASIL),
        (f"{AGENCIA}/economia/noticia/2026-12/selic", Secao.BRASIL, Secao.ECONOMIA),
        # Editoria sem seção correspondente: fica onde o feed colocou.
        (f"{AGENCIA}/saude/noticia/2026-12/vacina", Secao.BRASIL, Secao.BRASIL),
        # Outros sites não mudam, mesmo com o mesmo caminho.
        ("https://x.example/mundo/noticia", Secao.TECNOLOGIA, Secao.TECNOLOGIA),
    ],
)
def test_secao_pela_editoria_do_link(link, origem, destino):
    [item] = corrigir_secoes([_item(link, origem)])
    assert item.secao == destino


def test_cotidiano_do_infomoney_sai_da_edicao():
    # A seção Brasil é governo federal e Congresso; "/brasil/" ali é clima e cotidiano.
    assert corrigir_secoes([_item(f"{INFOMONEY}/brasil/onda-de-calor/")]) == []


def test_mudar_de_secao_nao_muda_o_modo():
    # D-010: título continua só título, e resumo continua podendo ir ao LLM.
    so_titulo = _item(CUBA)
    resumo = _item(f"{AGENCIA}/cultura/noticia/x", Secao.JUSTICA, "Agência Brasil", "resumo")
    assert [i.modo for i in corrigir_secoes([so_titulo, resumo])] == ["titulo", "resumo"]


def test_na_edicao_a_noticia_de_cuba_sai_em_mundo():
    edicao = gerar_edicao(
        ResultadoColeta(itens=[_item(CUBA)]), Estado(), ResumidorSemResumo(), date(2026, 12, 28)
    )
    texto = "\n".join(edicao.mensagens)
    assert "*Mundo*" in texto
    assert "*Economia*" not in texto
