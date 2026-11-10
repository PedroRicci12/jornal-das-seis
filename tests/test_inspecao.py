from datetime import UTC, date, datetime

from jornal_das_seis.coletores.base import Falha, ResultadoColeta
from jornal_das_seis.inspecao import formatar_coleta
from jornal_das_seis.modelos import Indicador, Item, Secao


def test_relatorio_agrupa_por_secao_e_mostra_falhas():
    resultado = ResultadoColeta(
        itens=[
            Item(
                id="1",
                secao=Secao.IA,
                fonte="Blog",
                titulo="Título A",
                link="https://x.example/a",
                trecho="t",
                publicado_em=datetime(2026, 11, 10, 12, tzinfo=UTC),
                modo="resumo",
                idioma="en",
            ),
            Item(
                id="2",
                secao=Secao.TECNOLOGIA,
                fonte="Site",
                titulo="Título B",
                link="https://x.example/b",
                trecho="",
                modo="titulo",
            ),
        ],
        indicadores=[
            Indicador(
                nome="Selic meta",
                valor=14.25,
                unidade="% a.a.",
                data_referencia=date(2026, 11, 5),
                fonte="BCB",
                link="https://api.bcb.gov.br/x",
            ),
        ],
        falhas=[Falha("Quebrada", "HTTP 503")],
    )
    texto = formatar_coleta(resultado)

    assert texto.index("## ia") < texto.index("## tecnologia")
    assert "Título A" in texto and "[resumo, en]" in texto and "10/11 09:00" in texto
    assert "Título B" in texto and "[titulo, pt]" in texto
    assert "Selic meta: 14,25 % a.a. (05/11/2026)" in texto
    assert "Quebrada: HTTP 503" in texto
    assert "2 itens, 1 indicador, 0 partidas, 1 falha" in texto


def test_relatorio_mostra_futebol_por_competicao():
    from jornal_das_seis.modelos import Partida

    def partida(id_, momento, inicio, status, gols=(None, None)):
        return Partida(
            id=id_,
            competicao="BSA",
            nome_competicao="Campeonato Brasileiro Série A",
            mandante=f"Casa{id_}",
            visitante=f"Fora{id_}",
            inicio=inicio,
            status=status,
            momento=momento,
            gols_mandante=gols[0],
            gols_visitante=gols[1],
        )

    resultado = ResultadoColeta(
        partidas=[
            partida(1, "ontem", datetime(2026, 11, 10, 19, tzinfo=UTC), "FINISHED", (2, 1)),
            partida(2, "ontem", datetime(2026, 11, 10, 20, tzinfo=UTC), "POSTPONED"),
            partida(3, "hoje", datetime(2026, 11, 11, 20, tzinfo=UTC), "TIMED"),
        ]
    )
    texto = formatar_coleta(resultado)

    assert "## futebol" in texto
    assert "Campeonato Brasileiro Série A" in texto
    assert "Ontem: Casa1 2 x 1 Fora1" in texto
    assert "Ontem: Casa2 x Fora2 (adiado)" in texto
    assert "Hoje 17:00: Casa3 x Fora3" in texto
    assert "3 partidas" in texto
