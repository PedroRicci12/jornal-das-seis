"""Edição compacta do WhatsApp (D-035): até 3 partes, rodízio por seção e rodapé."""

from datetime import UTC, date, datetime, timedelta

from jornal_das_seis.modelos import Indicador, Item, Partida, Secao
from jornal_das_seis.montagem import compactar, dividir_mensagens, rodape_omitidos

AGORA = datetime(2026, 11, 16, 9, 0, tzinfo=UTC)
HOJE = date(2026, 11, 16)
SECOES = [Secao.IA, Secao.COMPUTADORES, Secao.TECNOLOGIA, Secao.BRASIL, Secao.SAO_PAULO]


def _item(n, secao):
    return Item(
        id=f"id{n}",
        secao=secao,
        fonte="F",
        titulo=f"Título longo da notícia número {n} com bastante texto para ocupar espaço",
        link=f"https://x.example/secao/noticia-com-um-caminho-comprido-{n}",
        trecho="Trecho da fonte.",
        publicado_em=AGORA - timedelta(hours=n),
    )


def _edicao_grande():
    # 3 notícias em 5 seções, na ordem que `selecionar` entrega (seção por seção)
    return [_item(10 * k + r, s) for k, s in enumerate(SECOES) for r in range(3)]


INDICADOR = Indicador(
    nome="Selic meta",
    valor=13.75,
    unidade="% a.a.",
    data_referencia=date(2026, 11, 16),
    fonte="BCB",
    link="https://api.bcb.gov.br/x",
)
PARTIDA = Partida(
    id=1,
    competicao="BSA",
    nome_competicao="Campeonato Brasileiro Série A",
    mandante="A",
    visitante="B",
    inicio=datetime(2026, 11, 15, 22, tzinfo=UTC),
    status="FINISHED",
    momento="ontem",
    gols_mandante=1,
    gols_visitante=0,
)


def _texto(blocos):
    return "\n".join(b.texto for b in blocos)


def test_nunca_passa_de_3_partes_de_700():
    blocos, _ = compactar(HOJE, _edicao_grande(), [INDICADOR], [PARTIDA], [])
    mensagens = dividir_mensagens(blocos, 700)
    assert len(mensagens) <= 3
    assert all(len(m) <= 700 for m in mensagens)


def test_indicadores_e_futebol_ficam_sempre():
    blocos, _ = compactar(HOJE, _edicao_grande(), [INDICADOR], [PARTIDA], [])
    texto = _texto(blocos)
    assert "Selic meta: 13,75 % a.a." in texto
    assert "Ontem: A 1 x 0 B" in texto


def test_toda_secao_aparece_antes_de_alguma_ganhar_a_segunda_noticia():
    itens = _edicao_grande()
    _, incluidos = compactar(HOJE, itens, [], [], [])
    secoes = [i.secao for i in incluidos]
    assert set(SECOES) <= set(secoes)  # todas as seções presentes
    assert len(incluidos) < len(itens)  # e nem tudo coube


def test_rodape_lista_as_omitidas_por_secao_na_ordem_do_jornal():
    itens = _edicao_grande()
    blocos, incluidos = compactar(HOJE, itens, [], [], [])
    omitidos = [i for i in itens if i not in incluidos]
    assert blocos[-1].texto == rodape_omitidos(omitidos)
    assert blocos[-1].texto.startswith("📲 _No Telegram: +")
    assert "edição completa com resumos" in blocos[-1].texto


def test_rodape_conta_por_secao():
    omitidos = [_item(1, Secao.BRASIL), _item(2, Secao.IA), _item(3, Secao.BRASIL)]
    assert rodape_omitidos(omitidos) == (
        "📲 _No Telegram: +1 em IA, +2 em Brasil (edição completa com resumos)_"
    )
    assert rodape_omitidos([]) is None


def test_edicao_pequena_sai_inteira_sem_rodape_e_sem_resumo():
    itens = [_item(1, Secao.IA), _item(2, Secao.BRASIL)]
    blocos, incluidos = compactar(HOJE, itens, [INDICADOR], [], [])
    assert incluidos == itens
    texto = _texto(blocos)
    assert "No Telegram" not in texto
    assert "Trecho da fonte" not in texto  # só título e link
    assert "https://x.example/secao/noticia-com-um-caminho-comprido-1" in texto


def test_rodizio_justo_mesmo_com_noticias_de_tamanhos_diferentes():
    # IA com títulos curtos; as outras seções com títulos longos que não cabem todos
    itens = []
    for k, secao in enumerate(SECOES + [Secao.CIDADES, Secao.ECONOMIA]):
        for r in range(3):
            item = _item(10 * k + r, secao)
            if secao == Secao.IA:
                item = item.model_copy(update={"titulo": f"Curto {r}", "link": f"https://x.ex/{r}"})
            itens.append(item)
    _, incluidos = compactar(HOJE, itens, [], [], [])
    contagem = {s: sum(i.secao == s for i in incluidos) for s in {i.secao for i in itens}}
    # nenhuma seção fica 2 notícias à frente de outra
    assert max(contagem.values()) - min(contagem.values()) <= 1
