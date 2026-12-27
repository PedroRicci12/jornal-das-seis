"""D-047 (21/12): seções Justiça, Mundo, Negócios e Cultura e o Ibovespa por notícia."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from jornal_das_seis.estado import SECOES_DA_SEMANA, RegistroSemana
from jornal_das_seis.fontes import carregar_fontes
from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.montagem import NOMES_SECOES
from jornal_das_seis.selecao import selecionar
from jornal_das_seis.semana import AREAS, SECOES_DA_LISTA, RedatorIndisponivel, montar_semana

FONTES = Path(__file__).parent.parent / "fontes" / "fontes.toml"
AGORA = datetime(2026, 12, 21, 9, tzinfo=UTC)


def _por_nome():
    return {f.nome: f for f in carregar_fontes(FONTES)}


def test_ordem_das_secoes():
    assert [s for s in Secao] == [
        Secao.ALERTA,
        Secao.IA,
        Secao.MODELOS_IA,
        Secao.COMPUTADORES,
        Secao.TECNOLOGIA,
        Secao.NEGOCIOS,
        Secao.BRASIL,
        Secao.JUSTICA,
        Secao.MUNDO,
        Secao.SAO_PAULO,
        Secao.CIDADES,
        Secao.ECONOMIA,
        Secao.CULTURA,
        Secao.OFERTAS,
        Secao.FUTEBOL,
    ]
    assert NOMES_SECOES[Secao.JUSTICA] == "Justiça"
    assert NOMES_SECOES[Secao.MUNDO] == "Mundo"
    assert NOMES_SECOES[Secao.NEGOCIOS] == "Negócios"
    assert NOMES_SECOES[Secao.CULTURA] == "Cultura"


def test_fontes_novas_com_secao_e_modo_certos():
    fontes = _por_nome()
    esperado = {
        "Agência Brasil: justiça": (Secao.JUSTICA, "resumo"),
        "Conjur": (Secao.JUSTICA, "titulo"),
        "Agência Brasil: internacional": (Secao.MUNDO, "resumo"),
        "BBC News Brasil": (Secao.MUNDO, "titulo"),
        "Startups.com.br": (Secao.NEGOCIOS, "titulo"),
        "Agência Brasil: cultura": (Secao.CULTURA, "resumo"),
        "Olhar Digital: cinema e streaming": (Secao.CULTURA, "titulo"),
    }
    for nome, (secao, modo) in esperado.items():
        assert (fontes[nome].secao, fontes[nome].modo) == (secao, modo), nome


def test_fontes_descartadas_nao_entram():
    urls = " ".join(f.url for f in carregar_fontes(FONTES))
    for proibida in ("neofeed.com.br", "news.un.org", "stf.jus.br"):
        assert proibida not in urls


# --- Ibovespa por notícia ------------------------------------------------------------


def _item(n, titulo, horas, fonte="Agência A", secao=Secao.ECONOMIA):
    return Item(
        id=f"id{n}",
        secao=secao,
        fonte=fonte,
        titulo=titulo,
        link=f"https://x.example/{n}",
        trecho="t",
        publicado_em=AGORA - timedelta(hours=horas),
        modo="resumo",
    )


def test_noticia_de_bolsa_ocupa_a_primeira_vaga_da_economia():
    itens = [
        _item(1, "Governo anuncia medida A", 1),
        _item(2, "Governo anuncia medida B", 2, "Agência B"),
        _item(3, "Inflação desacelera", 3),
        _item(4, "Bolsa avança 1% e fecha no maior nível do mês", 20, "Agência C"),
        _item(5, "Ibovespa cai com tensão fiscal", 30, "Agência C"),
    ]
    economia = [i.id for i in selecionar(itens) if i.secao == Secao.ECONOMIA]
    assert economia[0] == "id4"  # a de bolsa mais recente, mesmo sendo antiga
    assert len(economia) == 3 and "id5" not in economia


def test_sem_noticia_de_bolsa_a_economia_nao_muda():
    itens = [_item(1, "A", 1), _item(2, "B", 2, "Agência B"), _item(3, "C", 3)]
    assert [i.id for i in selecionar(itens)] == ["id1", "id2", "id3"]


def test_bolsa_em_outra_secao_nao_e_puxada():
    itens = [_item(1, "Bolsa de estudos abre inscrições", 1, secao=Secao.BRASIL)]
    assert [i.id for i in selecionar(itens)] == ["id1"]


# --- A semana com as seções novas ----------------------------------------------------


def test_semana_inclui_as_secoes_novas():
    for secao in (Secao.JUSTICA, Secao.MUNDO, Secao.NEGOCIOS, Secao.CULTURA):
        assert secao in SECOES_DA_SEMANA
    assert {Secao.JUSTICA, Secao.MUNDO, Secao.CULTURA} <= set(AREAS)
    assert Secao.NEGOCIOS in SECOES_DA_LISTA


def test_negocios_vai_para_tambem_na_semana_sem_llm():
    registro = RegistroSemana(
        id="n1",
        data=date(2026, 12, 18),
        secao=Secao.NEGOCIOS,
        titulo="Startup X capta R$ 10 milhões",
        link="https://x.example/n1",
        fonte="Startups.com.br",
    )
    semana = montar_semana([registro], RedatorIndisponivel())
    assert [r.id for r in semana.tambem[Secao.NEGOCIOS]] == ["n1"]


def test_bolsa_familia_e_bolsa_de_estudos_nao_contam_como_ibovespa():
    itens = [
        _item(1, "Governo anuncia medida A", 1),
        _item(2, "Governo anuncia medida B", 2, "Agência B"),
        _item(3, "Inflação desacelera", 3),
        _item(4, "Bolsa Família tem novo calendário de pagamentos", 20, "Agência C"),
        _item(5, "Bolsa-Família amplia benefício", 21, "Agência C"),
        _item(6, "Bolsa de estudos para economistas abre inscrições", 22, "Agência C"),
    ]
    economia = [i.id for i in selecionar(itens) if i.secao == Secao.ECONOMIA]
    assert economia == ["id1", "id2", "id4"]  # rodízio normal, sem puxar "bolsa"
