"""Resumo da semana aos domingos (D-046 e revisão de 21/12). Sem rede."""

import json
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from pydantic import SecretStr

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.coletores.bcb import ColetorBCB
from jornal_das_seis.edicao import gerar_edicao
from jornal_das_seis.entrega import _mensagens
from jornal_das_seis.estado import Estado, RegistroSemana
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.modelos import Indicador, Item, Resumo, Secao
from jornal_das_seis.montagem import LIMITE_MENSAGEM, linha_semana
from jornal_das_seis.resumidor import ResumidorSemResumo
from jornal_das_seis.resumidores.gemini import RedatorSemanalGemini
from jornal_das_seis.semana import RedatorIndisponivel, lista_fixa, montar_semana

DOMINGO = date(2026, 12, 6)
SABADO = date(2026, 12, 5)
CHAVE = "AIzaSy-chave-ficticia-para-teste-0000000"


def _item(n, secao=Secao.BRASIL, titulo=None, modo="resumo", fonte="Agência A"):
    return Item(
        id=f"id{n}",
        secao=secao,
        fonte=fonte,
        titulo=titulo or f"Notícia {n}",
        link=f"https://x.example/{n}",
        trecho=f"Trecho {n}.",
        publicado_em=datetime(2026, 12, 1, 9, tzinfo=UTC),
        modo=modo,
    )


def _registro(
    n, dia, secao=Secao.BRASIL, modo="resumo", fonte="Agência A", texto=None, resumido=True
):
    return RegistroSemana(
        id=f"id{n}",
        data=dia,
        secao=secao,
        titulo=f"Notícia {n}",
        link=f"https://x.example/{n}",
        fonte=fonte,
        modo=modo,
        texto=(texto or f"Senado aprova projeto {n} sobre orçamento.") if modo == "resumo" else "",
        resumido=resumido and modo == "resumo",
    )


# --- Estado: o que entra na semana ----------------------------------------------------


def test_semana_guarda_so_secoes_publicas_de_noticia():
    estado = Estado()
    itens = [
        _item(1, Secao.BRASIL),
        _item(2, Secao.CIDADES, "Notícia de uma cidade"),
        _item(3, Secao.OFERTAS),
        _item(4, Secao.ALERTA),
        _item(5, Secao.IA),
        _item(6, Secao.FUTEBOL),
    ]
    estado.registrar_semana(itens, SABADO)
    assert sorted(r.id for r in estado.semana) == ["id1", "id5"]
    assert "cidade" not in json.dumps(estado.model_dump(mode="json")).lower()


def test_texto_so_e_guardado_no_modo_resumo_e_prefere_o_resumo_aprovado():
    estado = Estado()
    itens = [
        _item(1, modo="resumo"),
        _item(2, modo="resumo"),
        _item(3, Secao.TECNOLOGIA, modo="titulo"),
    ]
    resumos = {
        "id1": Resumo(item_id="id1", texto="Resumo aprovado 1.", com_resumo=True),
        "id2": Resumo(item_id="id2", texto="Trecho 2.", com_resumo=False),
    }
    estado.registrar_semana(itens, SABADO, resumos)
    por_id = {r.id: r for r in estado.semana}
    assert por_id["id1"].texto == "Resumo aprovado 1." and por_id["id1"].modo == "resumo"
    assert por_id["id1"].resumido is True
    assert por_id["id2"].texto == "Trecho 2." and por_id["id2"].resumido is False
    assert por_id["id3"].texto == "" and por_id["id3"].modo == "titulo"


def test_registro_antigo_sem_campos_novos_vira_so_titulo():
    antigo = {
        "id": "x",
        "data": "2026-12-15",
        "secao": "brasil",
        "titulo": "T",
        "link": "https://x.example/x",
        "fonte": "F",
    }
    registro = RegistroSemana.model_validate(antigo)
    assert registro.modo == "titulo" and registro.texto == "" and registro.resumido is False


def test_semana_nao_duplica_e_poda_depois_de_14_dias():
    estado = Estado()
    estado.registrar_semana([_item(1)], SABADO - timedelta(days=20))
    estado.registrar_semana([_item(2)], SABADO)
    estado.registrar_semana([_item(2)], SABADO)
    estado.podar(SABADO)
    assert [r.id for r in estado.semana] == ["id2"]


def test_da_semana_pega_de_segunda_a_sabado():
    estado = Estado()
    estado.semana = [
        _registro(1, date(2026, 11, 29)),  # domingo anterior: fora
        _registro(2, date(2026, 11, 30)),  # segunda
        _registro(3, SABADO),
        _registro(4, DOMINGO),  # hoje: fora
    ]
    assert [r.id for r in estado.da_semana(DOMINGO)] == ["id2", "id3"]


# --- Regra fixa, sem LLM --------------------------------------------------------------


def test_lista_fixa_rodizio_entre_fontes_mais_recentes_no_maximo_3():
    registros = [
        _registro(1, date(2026, 12, 1), Secao.TECNOLOGIA, "titulo", "Fonte A"),
        _registro(2, date(2026, 12, 4), Secao.TECNOLOGIA, "titulo", "Fonte A"),
        _registro(3, date(2026, 12, 5), Secao.TECNOLOGIA, "titulo", "Fonte A"),
        _registro(4, date(2026, 12, 2), Secao.TECNOLOGIA, "titulo", "Fonte B"),
    ]
    assert [r.id for r in lista_fixa(registros)] == ["id3", "id4", "id2"]


# --- Redator com Gemini mockado: só escolhe ids; o texto vem dos resumos checados ----


def _resposta(escolhas: list[dict], status=200) -> httpx.Response:
    texto = json.dumps({"escolhas": escolhas})
    corpo = {
        "steps": [{"type": "model_output", "content": [{"type": "text", "text": texto}]}],
        "usage": {"total_input_tokens": 300, "total_output_tokens": 30},
    }
    return httpx.Response(status, json=corpo)


def _redator(handler, pedidos=None):
    def registrar(request):
        if pedidos is not None:
            pedidos.append(request)
        return handler(request)

    cliente = httpx.Client(transport=httpx.MockTransport(registrar))
    return RedatorSemanalGemini(SecretStr(CHAVE), cliente, esperar=lambda s: None)


def test_so_itens_do_modo_resumo_vao_ao_gemini():
    """Regressão da D-010: títulos de fontes "só título" nunca vão ao LLM."""
    registros = [
        _registro(1, SABADO),
        _registro(2, SABADO, Secao.TECNOLOGIA, "titulo", "Tecnoblog"),
        _registro(3, SABADO, Secao.ECONOMIA, "titulo", "InfoMoney"),
    ]
    pedidos: list[httpx.Request] = []
    redator = _redator(lambda r: _resposta([{"area": "brasil", "ids": ["id1"]}]), pedidos)
    semana = montar_semana(registros, redator)
    [req] = pedidos
    corpo = json.loads(req.content)["input"]
    assert "Notícia 1" in corpo
    assert "Notícia 2" not in corpo and "Notícia 3" not in corpo
    assert CHAVE not in str(req.url)
    assert semana.paragrafos == {Secao.BRASIL: "Senado aprova projeto 1 sobre orçamento."}
    assert [r.id for r in semana.tambem[Secao.TECNOLOGIA]] == ["id2"]


def test_paragrafo_junta_os_resumos_escolhidos_na_ordem_do_modelo():
    registros = [
        _registro(1, SABADO, texto="Senado aprova o Orçamento de 2027"),  # sem ponto final
        _registro(2, SABADO, texto="Câmara aprova o vale-cultura."),
        _registro(3, SABADO, texto="Comissão debate as enchentes."),
        _registro(4, SABADO, texto="Senado vota vetos."),
        _registro(9, SABADO, resumido=False),  # sem resumo aprovado: entra pelo título
    ]
    escolhas = [{"area": "brasil", "ids": ["id2", "inventado", "id1", "id9", "id2", "id3"]}]
    semana = montar_semana(registros, _redator(lambda r: _resposta(escolhas)))
    assert semana.paragrafos[Secao.BRASIL] == (
        "Câmara aprova o vale-cultura. Senado aprova o Orçamento de 2027. Notícia 9."
    )


def test_id_de_outra_area_e_descartado():
    registros = [_registro(1, SABADO), _registro(2, SABADO, Secao.IA)]
    escolhas = [{"area": "brasil", "ids": ["id2"]}, {"area": "ia", "ids": ["id2"]}]
    semana = montar_semana(registros, _redator(lambda r: _resposta(escolhas)))
    assert Secao.BRASIL not in semana.paragrafos
    assert [r.id for r in semana.reservas[Secao.BRASIL]] == ["id1"]
    assert semana.paragrafos[Secao.IA] == "Senado aprova projeto 2 sobre orçamento."


@pytest.mark.parametrize("status", [429, 500])
def test_falha_do_gemini_faz_todas_as_areas_cairem_para_a_lista(status):
    registros = [_registro(1, SABADO), _registro(2, SABADO, Secao.IA)]
    semana = montar_semana(registros, _redator(lambda r: httpx.Response(status)))
    assert semana.paragrafos == {}
    assert set(semana.reservas) == {Secao.BRASIL, Secao.IA}


def test_sem_registros_do_modo_resumo_nao_chama_o_modelo():
    pedidos: list[httpx.Request] = []
    registros = [_registro(2, SABADO, Secao.TECNOLOGIA, "titulo", "Tecnoblog")]
    semana = montar_semana(registros, _redator(lambda r: _resposta([]), pedidos))
    assert pedidos == []
    assert semana.paragrafos == {} and semana.reservas == {}


# --- Economia: início x fim da semana (BCB) -------------------------------------------

DOLAR = Fonte(
    secao="economia",
    nome="Dólar comercial (venda)",
    tipo="bcb_sgs",
    url="https://api.bcb.gov.br/dados/serie/bcdata.sgs.1/dados",
    modo="titulo",
    idioma="pt",
    unidade="R$",
)


def test_bcb_guarda_o_primeiro_valor_da_semana():
    dados = [
        {"data": "27/11/2026", "valor": "5.50"},
        {"data": "30/11/2026", "valor": "5.61"},
        {"data": "02/12/2026", "valor": "5.65"},
        {"data": "04/12/2026", "valor": "5.69"},
    ]
    cliente = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=dados)))
    agora = datetime(2026, 12, 6, 8, 50, tzinfo=UTC)  # domingo 05:50 em Brasília
    [ind] = ColetorBCB(DOLAR).coletar(cliente, agora)
    assert ind.inicio_semana == date(2026, 11, 30) and ind.valor_inicio_semana == 5.61
    assert ind.data_referencia == date(2026, 12, 4) and ind.valor == 5.69


def _indicador(**kw):
    base = {
        "nome": "Dólar comercial (venda)",
        "valor": 5.69,
        "unidade": "R$",
        "data_referencia": date(2026, 12, 4),
        "fonte": "Banco Central do Brasil (SGS)",
        "link": "https://api.bcb.gov.br/dados/serie/bcdata.sgs.1/dados",
        "inicio_semana": date(2026, 11, 30),
        "valor_inicio_semana": 5.61,
    }
    return Indicador(**(base | kw))


def test_linha_da_semana_mostra_inicio_e_fim():
    esperado = "Dólar comercial (venda): R$ 5,61 (30/11) → R$ 5,69 (04/12)"
    assert linha_semana(_indicador()) == esperado
    selic = _indicador(nome="Selic meta", unidade="% a.a.", valor=13.75, valor_inicio_semana=13.75)
    assert linha_semana(selic) == "Selic meta: 13,75 % a.a. (30/11) → 13,75 % a.a. (04/12)"
    assert linha_semana(_indicador(mensal=True)) is None  # IPCA não entra
    assert linha_semana(_indicador(inicio_semana=None, valor_inicio_semana=None)) is None


# --- Edição de domingo: a semana numa mensagem própria --------------------------------


class RedatorFalso:
    def __init__(self, textos):
        self.textos = textos
        self.recebido = None

    def redigir(self, por_area):
        self.recebido = por_area
        return {area: texto for area, texto in self.textos.items() if area in por_area}


def _estado_com_semana():
    estado = Estado()
    estado.semana = [
        _registro(1, date(2026, 12, 1)),
        _registro(2, date(2026, 12, 2), Secao.IA),
        _registro(3, date(2026, 12, 3), Secao.TECNOLOGIA, "titulo", "Tecnoblog"),
    ]
    return estado


def _edicao_de_domingo(redator, itens=10):
    coleta = ResultadoColeta(
        itens=[_item(n + 100, Secao.BRASIL) for n in range(itens)], indicadores=[_indicador()]
    )
    return gerar_edicao(
        coleta, _estado_com_semana(), ResumidorSemResumo(), DOMINGO, redator_semana=redator
    )


def test_semana_comeca_numa_mensagem_nova():
    redator = RedatorFalso({Secao.BRASIL: "O Senado aprova projeto 1 sobre orçamento."})
    edicao = _edicao_de_domingo(redator)
    [inicio] = [n for n, m in enumerate(edicao.mensagens) if "📰 *A semana*" in m]
    assert "*A semana*" not in "".join(edicao.mensagens[:inicio])
    semana = edicao.mensagens[inicio]
    assert semana.split(" ", 1)[1].startswith("📰 *A semana* · 30/11 a 05/12")
    assert "Notícia 10" not in "".join(edicao.mensagens[inicio:])  # nada da edição ali
    assert all(len(m) <= LIMITE_MENSAGEM for m in edicao.mensagens)
    texto = chr(10).join(edicao.mensagens[inicio:])
    assert "*Brasil*" in texto and "O Senado aprova projeto 1" in texto
    assert "• *Notícia 2*" in texto  # IA sem parágrafo: lista de títulos
    assert "_Também na semana_" in texto and "• *Notícia 3*" in texto
    assert "R$ 5,61 (30/11) → R$ 5,69 (04/12)" in texto
    assert set(redator.recebido) == {Secao.BRASIL, Secao.IA}


def test_semana_curta_tambem_vai_para_outra_mensagem():
    edicao = _edicao_de_domingo(RedatorIndisponivel(), itens=1)
    assert len(edicao.mensagens) >= 2
    assert "A semana" not in edicao.mensagens[0]


def test_telegram_e_email_mantem_a_separacao():
    edicao = _edicao_de_domingo(RedatorIndisponivel(), itens=1)

    class Canal:
        def __init__(self, nome, limite):
            self.nome, self.limite_caracteres = nome, limite

    telegram = _mensagens(edicao.blocos, Canal("telegram", 4096))
    assert len(telegram) == 2 and "A semana" in telegram[1]
    [email] = _mensagens(edicao.blocos, Canal("email", None))
    assert "———" in email.split("A semana")[0]


def test_dia_de_semana_nao_tem_o_bloco():
    redator = RedatorFalso({})
    coleta = ResultadoColeta(itens=[_item(7)])
    edicao = gerar_edicao(
        coleta, _estado_com_semana(), ResumidorSemResumo(), SABADO, redator_semana=redator
    )
    assert "A semana" not in chr(10).join(edicao.mensagens)
    assert redator.recebido is None


def test_paragrafo_longo_quebra_entre_frases_sem_cortar_palavra():
    frase = "O Senado aprova projeto 1 sobre orçamento e segue para a Câmara dos Deputados."
    paragrafo = " ".join([frase] * 10)  # ~800 caracteres
    redator = RedatorFalso({Secao.BRASIL: paragrafo})
    edicao = _edicao_de_domingo(redator)
    assert all(len(m) <= LIMITE_MENSAGEM for m in edicao.mensagens)
    texto = chr(10).join(edicao.mensagens)
    assert texto.count(frase) == 10  # nenhuma frase partida
