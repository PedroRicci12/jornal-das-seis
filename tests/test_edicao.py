"""Edição de ponta a ponta: coleta (fake) → dedup → seleção → resumo → mensagens."""

from datetime import UTC, date, datetime, timedelta

from jornal_das_seis.coletores.base import Falha, ResultadoColeta
from jornal_das_seis.edicao import gerar_edicao
from jornal_das_seis.estado import Estado
from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.resumidor import ResumidorSemResumo

AGORA = datetime(2026, 11, 11, 9, 0, tzinfo=UTC)
HOJE = date(2026, 11, 11)


def _item(n, secao=Secao.BRASIL, fonte="Agência A", titulo=None):
    return Item(
        id=f"id{n}",
        secao=secao,
        fonte=fonte,
        titulo=titulo or f"Notícia {n}",
        link=f"https://x.example/{n}",
        trecho=f"Trecho {n}. " + "Texto longo da fonte. " * 8,  # vai ao resumidor (D-048)
        publicado_em=AGORA - timedelta(hours=n),
        modo="resumo",
    )


def _coleta():
    return ResultadoColeta(
        itens=[
            _item(1),
            _item(2, fonte="Agência B", titulo="Notícia 1"),  # mesmo título: repetido
            _item(3),
            _item(4),
            _item(5),  # 4 itens únicos em Brasil -> só 3 entram
            _item(6, secao=Secao.IA),
        ],
        falhas=[Falha("Fonte Fora do Ar", "HTTP 503")],
    )


def test_edicao_completa_respeita_limite_dedup_e_selecao():
    edicao = gerar_edicao(_coleta(), Estado(), ResumidorSemResumo(), HOJE, limite=700)

    assert [i.id for i in edicao.itens] == ["id6", "id1", "id3", "id4"]  # IA, depois 3 de Brasil
    assert all(len(m) <= 700 for m in edicao.mensagens)
    texto = "\n".join(edicao.mensagens)
    assert texto.count("Notícia 1*") == 1
    assert "https://x.example/5" not in texto
    assert "_(sem resumo)_" in texto
    assert "Fontes indisponíveis hoje: Fonte Fora do Ar" in texto


def test_segunda_execucao_com_o_estado_da_primeira_nao_repete():
    estado = Estado()
    primeira = gerar_edicao(_coleta(), estado, ResumidorSemResumo(), HOJE)
    estado.registrar(primeira.itens, HOJE)  # o que o envio (Etapa 7) fará após sucesso

    segunda = gerar_edicao(_coleta(), estado, ResumidorSemResumo(), HOJE)
    assert [i.id for i in segunda.itens] == ["id5"]  # só o que sobrou


def test_promocao_brasileira_vai_para_ofertas_e_nao_ocupa_vaga_da_secao():
    """D-042: a oferta brasileira sai de Tecnologia e entra em "Ofertas", antes do Futebol."""
    coleta = ResultadoColeta(
        itens=[
            _item(1, secao=Secao.TECNOLOGIA, titulo="Monitores em promoção na Amazon"),
            _item(2, secao=Secao.TECNOLOGIA),
            _item(3, secao=Secao.TECNOLOGIA),
            _item(4, secao=Secao.TECNOLOGIA),
        ]
    )
    edicao = gerar_edicao(coleta, Estado(), ResumidorSemResumo(), HOJE)
    assert [i.id for i in edicao.itens] == ["id2", "id3", "id4", "id1"]
    assert [i.secao for i in edicao.itens][-1] == Secao.OFERTAS
    texto = chr(10).join(edicao.mensagens)
    assert texto.index("*Tecnologia*") < texto.index("*Ofertas (válidas no Brasil)*")


def test_ofertas_nao_vao_ao_resumidor_e_sao_no_maximo_3():
    class Espiao(ResumidorSemResumo):
        recebidos: list = []

        def resumir(self, itens):
            Espiao.recebidos = list(itens)
            return super().resumir(itens)

    itens = [
        _item(n, secao=Secao.COMPUTADORES, titulo=f"SSD {n} em promoção no Mercado Livre")
        for n in range(1, 6)
    ]
    edicao = gerar_edicao(ResultadoColeta(itens=itens), Estado(), Espiao(), HOJE)
    ofertas = [i for i in edicao.itens if i.secao == Secao.OFERTAS]
    assert len(ofertas) == 3
    assert all(i.secao != Secao.OFERTAS for i in Espiao.recebidos)


def test_promocao_estrangeira_nao_entra():
    coleta = ResultadoColeta(
        itens=[_item(1, secao=Secao.COMPUTADORES, titulo="Save $50 on this keyboard at Amazon")]
    )
    assert gerar_edicao(coleta, Estado(), ResumidorSemResumo(), HOJE).itens == []


def test_exportar_fontes_traz_so_itens_com_resumo_do_llm():
    from jornal_das_seis.edicao import Edicao, exportar_fontes
    from jornal_das_seis.modelos import Resumo

    a, b = _item(1), _item(2)
    edicao = Edicao(
        mensagens=[],
        itens=[a, b],
        resumos={
            "id1": Resumo(item_id="id1", texto="Resumo fiel.", com_resumo=True),
            "id2": Resumo(item_id="id2", texto="Trecho 2.", com_resumo=False),
        },
    )
    texto = exportar_fontes(edicao)
    assert "## id1" in texto and "Trecho da fonte: Trecho 1." in texto
    assert "Resumo do LLM: Resumo fiel." in texto
    assert "id2" not in texto


def test_gerar_edicao_nao_altera_o_estado():
    estado = Estado()
    gerar_edicao(_coleta(), estado, ResumidorSemResumo(), HOJE)
    assert estado.links == {} and estado.titulos == {}


def test_alerta_switch2_vem_no_topo_e_nao_ocupa_vaga_de_ofertas():
    """D-045: o alerta aparece logo depois do cabeçalho, fora do limite de 3 por seção."""
    itens = [
        _item(n, secao=Secao.COMPUTADORES, titulo=f"SSD {n} em promoção no Mercado Livre")
        for n in range(1, 4)
    ]
    itens.append(
        _item(
            9,
            secao=Secao.TECNOLOGIA,
            titulo="Nintendo Switch 2 tem uma das melhores ofertas até hoje na Amazon",
        )
    )
    edicao = gerar_edicao(ResultadoColeta(itens=itens), Estado(), ResumidorSemResumo(), HOJE)
    assert [i.secao for i in edicao.itens].count(Secao.OFERTAS) == 3
    assert edicao.itens[0].id == "id9" and edicao.itens[0].secao == Secao.ALERTA
    texto = chr(10).join(edicao.mensagens)
    assert (
        texto.index("*Jornal das Seis*")
        < texto.index("Alerta: Nintendo Switch 2")
        < (texto.index("*Ofertas (válidas no Brasil)*"))
    )
