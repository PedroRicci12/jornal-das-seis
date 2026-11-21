"""Seleção por seção, montagem da edição e divisão em mensagens (D-022, D-023)."""

from datetime import UTC, date, datetime, timedelta

import pytest

from jornal_das_seis.modelos import Indicador, Item, Partida, Resumo, Secao
from jornal_das_seis.montagem import (
    Bloco,
    dividir_mensagens,
    montar_blocos,
)
from jornal_das_seis.selecao import selecionar

AGORA = datetime(2026, 11, 11, 9, 0, tzinfo=UTC)
HOJE = date(2026, 11, 11)  # quarta-feira


def _item(
    n, secao=Secao.IA, fonte="Fonte A", horas=0, modo="resumo", titulo=None, trecho="Trecho."
):
    return Item(
        id=f"id{n}",
        secao=secao,
        fonte=fonte,
        titulo=titulo or f"Título {n}",
        link=f"https://x.example/noticia/{n}",
        trecho=trecho if modo == "resumo" else "",
        publicado_em=AGORA - timedelta(hours=horas),
        modo=modo,
    )


# --- seleção ------------------------------------------------------------------


def test_selecao_alterna_fontes_e_prefere_recentes():
    itens = [
        _item(1, fonte="A", horas=1),
        _item(2, fonte="A", horas=2),
        _item(3, fonte="A", horas=3),
        _item(4, fonte="B", horas=10),
        _item(5, fonte="B", horas=5),
    ]
    escolhidos = selecionar(itens, por_secao=3)
    # rodízio A, B, A, sempre o mais recente de cada fonte
    assert [i.id for i in escolhidos] == ["id1", "id5", "id2"]


def test_selecao_respeita_limite_por_secao_e_mantem_ordem_das_secoes():
    itens = [_item(n, secao=Secao.TECNOLOGIA) for n in range(5)] + [_item(9, secao=Secao.IA)]
    escolhidos = selecionar(itens, por_secao=3)
    assert [i.secao for i in escolhidos] == [Secao.IA] + [Secao.TECNOLOGIA] * 3


# --- montagem -------------------------------------------------------------------


def _resumos(itens):
    return {i.id: Resumo(item_id=i.id, texto=i.trecho, com_resumo=False) for i in itens}


def test_cabecalho_ordem_das_secoes_e_secao_vazia_omitida():
    itens = [_item(1, secao=Secao.ECONOMIA), _item(2, secao=Secao.IA)]
    blocos = montar_blocos(HOJE, itens, _resumos(itens), [], [], [])
    texto = "\n".join(b.texto for b in blocos)

    assert blocos[0].texto == "*Jornal das Seis* · qua, 11/11/2026"
    assert texto.index("*IA*") < texto.index("*Economia*")
    assert "*Futebol*" not in texto and "*Cidades*" not in texto


def test_item_resumo_tem_texto_marcado_e_link():
    item = _item(1, trecho="Um trecho da fonte.")
    [_, cab, bloco] = montar_blocos(HOJE, [item], _resumos([item]), [], [], [])
    assert cab.cabecalho and cab.texto == "*IA*"
    assert bloco.texto == (
        "• *Título 1*\nUm trecho da fonte. _(sem resumo)_\nhttps://x.example/noticia/1"
    )
    assert bloco.curto == "• *Título 1*\nhttps://x.example/noticia/1"


def test_item_modo_titulo_so_titulo_e_link():
    item = _item(1, modo="titulo")
    bloco = montar_blocos(HOJE, [item], {}, [], [], [])[-1]
    assert bloco.texto == "• *Título 1*\nhttps://x.example/noticia/1"
    assert "sem resumo" not in bloco.texto


def test_texto_do_resumo_e_cortado():
    item = _item(1, trecho="palavra " * 60)
    bloco = montar_blocos(HOJE, [item], _resumos([item]), [], [], [])[-1]
    linha_texto = bloco.texto.splitlines()[1]
    assert len(linha_texto) <= 150 + len(" _(sem resumo)_")


def test_indicadores_e_futebol_sem_placar_nunca_zero():
    indicadores = [
        Indicador(
            nome="Selic meta",
            valor=13.75,
            unidade="% a.a.",
            data_referencia=date(2026, 11, 10),
            fonte="BCB",
            link="https://api.bcb.gov.br/x",
        ),
    ]
    partidas = [
        Partida(
            id=1,
            competicao="PL",
            nome_competicao="Premier League",
            mandante="A",
            visitante="B",
            inicio=datetime(2026, 11, 10, 19, tzinfo=UTC),
            status="FINISHED",
            momento="ontem",
            gols_mandante=2,
            gols_visitante=1,
        ),
        Partida(
            id=2,
            competicao="PL",
            nome_competicao="Premier League",
            mandante="C",
            visitante="D",
            inicio=datetime(2026, 11, 10, 20, tzinfo=UTC),
            status="POSTPONED",
            momento="ontem",
        ),
    ]
    texto = "\n".join(b.texto for b in montar_blocos(HOJE, [], {}, indicadores, partidas, []))

    assert "Selic meta: 13,75 % a.a. (10/11/2026)" in texto
    assert "_Premier League_" in texto
    assert "Ontem: A 2 x 1 B" in texto
    assert "Ontem: C x D (adiado)" in texto
    assert "0 x 0" not in texto


def test_rodape_lista_fontes_indisponiveis():
    blocos = montar_blocos(HOJE, [], {}, [], [], ["Agência X", "Fonte Y"])
    assert blocos[-1].texto == "_Fontes indisponíveis hoje: Agência X, Fonte Y_"


# --- divisão em mensagens ---------------------------------------------------------


def _blocos_grandes(n: int) -> list[Bloco]:
    blocos = [Bloco("*Jornal das Seis* · qua, 11/11/2026"), Bloco("*IA*", cabecalho=True)]
    for i in range(n):
        texto = f"• *Título {i} com ção e 📰*\n" + ("ação " * 20) + f"\nhttps://x.example/{i}"
        blocos.append(Bloco(texto, curto=f"• *Título {i}*\nhttps://x.example/{i}"))
    return blocos


@pytest.mark.parametrize("limite", [300, 700])
def test_toda_mensagem_cabe_no_limite_e_nenhum_item_e_partido(limite):
    blocos = _blocos_grandes(12)
    mensagens = dividir_mensagens(blocos, limite)

    assert len(mensagens) > 1
    assert all(len(m) <= limite for m in mensagens)
    for i in range(12):  # cada item inteiro em exatamente uma mensagem
        assert sum(f"https://x.example/{i}\n" in m + "\n" for m in mensagens) == 1


def test_partes_numeradas():
    mensagens = dividir_mensagens(_blocos_grandes(12), 700)
    total = len(mensagens)
    assert mensagens[0].startswith(f"(1/{total}) ")
    assert mensagens[-1].startswith(f"({total}/{total}) ")


def test_cabecalho_de_secao_nunca_fica_orfao():
    blocos = [Bloco("x" * 250), Bloco("*IA*", cabecalho=True), Bloco("y" * 250)]
    mensagens = dividir_mensagens(blocos, 300)
    for m in mensagens:
        assert not m.rstrip().endswith("*IA*")
    assert any("*IA*\n" + "y" * 10 in m for m in mensagens)


def test_bloco_gigante_perde_o_texto_e_depois_e_quebrado_em_linhas():
    curto = "• *Título*\nhttps://x.example/curto"
    grande = Bloco("• *Título*\n" + "z" * 900 + "\nhttps://x.example/curto", curto=curto)
    [msg] = dividir_mensagens([grande], 300)
    assert msg == curto

    sem_curto = Bloco("linha1 " + "k" * 500 + "\nlinha2")
    mensagens = dividir_mensagens([sem_curto], 300)
    assert all(len(m) <= 300 for m in mensagens)
    assert "".join(m.split(") ", 1)[-1] for m in mensagens).replace("\n", "").startswith("linha1")


def test_uma_mensagem_so_nao_tem_numeracao():
    assert dividir_mensagens([Bloco("curta")], 700) == ["curta"]


# --- ajustes depois da 1ª edição real (12/11) ---------------------------------


def test_indicador_mensal_mostra_o_mes_de_referencia():
    from jornal_das_seis.montagem import linha_indicador

    ipca = Indicador(
        nome="IPCA (variação mensal)",
        valor=0.82,
        unidade="%",
        data_referencia=date(2026, 9, 1),
        fonte="BCB",
        link="https://api.bcb.gov.br/x",
        mensal=True,
    )
    selic = Indicador(
        nome="Selic meta",
        valor=13.75,
        unidade="% a.a.",
        data_referencia=date(2026, 11, 12),
        fonte="BCB",
        link="https://api.bcb.gov.br/y",
    )
    assert linha_indicador(ipca) == "IPCA (variação mensal): 0,82 % (set/2026)"
    assert linha_indicador(selic) == "Selic meta: 13,75 % a.a. (12/11/2026)"


def test_resumo_que_so_repete_o_titulo_e_omitido():
    titulo = "Agro paulista registra superávit de US$ 17,58 bilhões de janeiro a outubro de 2026"
    item = _item(1, titulo=titulo)
    repetido = Resumo(item_id="id1", texto=titulo + ".", com_resumo=True)
    bloco = montar_blocos(HOJE, [item], {"id1": repetido}, [], [], [])[-1]
    assert bloco.texto == f"• *{titulo}*\nhttps://x.example/noticia/1"


def test_resumo_que_acrescenta_informacao_fica():
    item = _item(1, titulo="Congresso Nacional realiza sessão nesta quinta-feira")
    util = Resumo(
        item_id="id1", texto="Sessão do Congresso tem 24 projetos na pauta.", com_resumo=True
    )
    bloco = montar_blocos(HOJE, [item], {"id1": util}, [], [], [])[-1]
    assert "24 projetos" in bloco.texto


# --- D-036: "R$ (" leva HTTP 403 no CallMeBot (sondas de 18/11) ---------------------


def _dolar():
    return Indicador(
        nome="Dólar comercial (venda)",
        valor=5.79,
        unidade="R$",
        data_referencia=date(2026, 11, 17),
        fonte="BCB",
        link="https://api.bcb.gov.br/z",
    )


def test_dolar_sai_com_o_simbolo_antes_do_valor():
    from jornal_das_seis.montagem import linha_indicador

    assert linha_indicador(_dolar()) == "Dólar comercial (venda): R$ 5,79 (17/11/2026)"


def test_nenhuma_mensagem_do_whatsapp_tem_cifrao_seguido_de_parentese():
    import re

    blocos = montar_blocos(HOJE, [_item(1)], {}, [_dolar()], [], [])
    for mensagem in dividir_mensagens(blocos, 700):
        assert not re.search(r"\$\s*[({]", mensagem)


# --- D-039: links "onde assistir" no fim da seção Futebol ------------------------------


def _partida(n: int, momento: str) -> Partida:
    return Partida(
        id=n,
        competicao="BSA",
        nome_competicao="Campeonato Brasileiro Série A",
        mandante=f"Time {n}",
        visitante=f"Rival {n}",
        inicio=datetime(2026, 11, 11, 22, 30, tzinfo=UTC),
        status="TIMED" if momento == "hoje" else "FINISHED",
        momento=momento,
        gols_mandante=None if momento == "hoje" else 1,
        gols_visitante=None if momento == "hoje" else 0,
    )


LINK_GE = "https://ge.globo.com/agenda/"
LINK_CAZE = "https://www.youtube.com/@CazeTV/streams"


def test_jogo_hoje_poe_os_links_onde_assistir_no_fim_do_futebol():
    blocos = montar_blocos(HOJE, [], {}, [], [_partida(1, "ontem"), _partida(2, "hoje")], [])
    ultimo = blocos[-1].texto
    assert ultimo == (f"📺 _Onde assistir:_ {LINK_GE}\n▶️ _Cazé TV ao vivo:_ {LINK_CAZE}")
    assert "Time 2 x Rival 2" in blocos[-2].texto  # depois dos jogos


@pytest.mark.parametrize("partidas", [[], [_partida(1, "ontem")]])
def test_sem_jogo_hoje_nao_ha_links(partidas):
    texto = "\n".join(b.texto for b in montar_blocos(HOJE, [], {}, [], partidas, []))
    assert LINK_GE not in texto and LINK_CAZE not in texto


def test_links_saem_inteiros_no_whatsapp_e_no_telegram():
    from jornal_das_seis.montagem import para_html

    blocos = montar_blocos(HOJE, [_item(n) for n in range(1, 8)], {}, [], [_partida(9, "hoje")], [])
    mensagens = dividir_mensagens(blocos, 700)
    assert all(len(m) <= 700 for m in mensagens)
    final = mensagens[-1]
    for link in (LINK_GE, LINK_CAZE):
        assert f" {link}\n" in final + "\n"  # o link termina na quebra de linha, sem "_"
    html = para_html(final)
    assert f"<i>Onde assistir:</i> {LINK_GE}" in html
    assert f"<i>Cazé TV ao vivo:</i> {LINK_CAZE}" in html


# --- D-041: limite de 640 (o CallMeBot acrescenta um aviso próprio, 21/11) -----------


def test_limite_padrao_e_640_com_folga_para_o_aviso_do_callmebot():
    from jornal_das_seis.montagem import LIMITE_MENSAGEM

    assert LIMITE_MENSAGEM == 640
    blocos = montar_blocos(HOJE, [_item(n) for n in range(1, 30)], {}, [], [], [])
    mensagens = dividir_mensagens(blocos)
    assert len(mensagens) > 1
    assert all(len(m) <= 640 for m in mensagens)
