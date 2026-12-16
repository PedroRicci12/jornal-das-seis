"""Resumo da semana aos domingos (D-046). Sem rede: Gemini e BCB mockados."""

import json
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from pydantic import SecretStr

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.coletores.bcb import ColetorBCB
from jornal_das_seis.edicao import gerar_edicao
from jornal_das_seis.estado import Estado, RegistroSemana
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.modelos import Indicador, Item, Secao
from jornal_das_seis.montagem import linha_semana
from jornal_das_seis.resumidor import ResumidorSemResumo
from jornal_das_seis.resumidores.gemini import SeletorSemanalGemini

DOMINGO = date(2026, 12, 6)
SABADO = date(2026, 12, 5)
CHAVE = "AIzaSy-chave-ficticia-para-teste-0000000"


def _item(n, secao=Secao.BRASIL, titulo=None):
    return Item(
        id=f"id{n}",
        secao=secao,
        fonte="Agência A",
        titulo=titulo or f"Notícia {n}",
        link=f"https://x.example/{n}",
        trecho=f"Trecho {n}.",
        publicado_em=datetime(2026, 12, 1, 9, tzinfo=UTC),
        modo="resumo",
    )


def _registro(n, dia, secao=Secao.BRASIL):
    return RegistroSemana(
        id=f"id{n}",
        data=dia,
        secao=secao,
        titulo=f"Notícia {n}",
        link=f"https://x.example/{n}",
        fonte="Agência A",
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


# --- Seletor com Gemini mockado -------------------------------------------------------


def _resposta(ids: list[str], status=200) -> httpx.Response:
    corpo = {
        "steps": [
            {
                "type": "model_output",
                "content": [{"type": "text", "text": json.dumps({"ids": ids})}],
            }
        ],
        "usage": {"total_input_tokens": 300, "total_output_tokens": 20},
    }
    return httpx.Response(status, json=corpo)


def _seletor(handler, pedidos=None):
    def registrar(request):
        if pedidos is not None:
            pedidos.append(request)
        return handler(request)

    cliente = httpx.Client(transport=httpx.MockTransport(registrar))
    return SeletorSemanalGemini(SecretStr(CHAVE), cliente, esperar=lambda s: None)


def test_seletor_valida_ids_limita_3_por_secao_e_mantem_a_ordem():
    registros = [_registro(n, SABADO) for n in range(1, 6)] + [_registro(9, SABADO, Secao.IA)]
    pedidos: list[httpx.Request] = []
    seletor = _seletor(
        lambda r: _resposta(["id5", "inventado", "id1", "id2", "id3", "id9", "id1"]), pedidos
    )
    escolhidos = seletor.escolher(registros)
    assert [r.id for r in escolhidos] == ["id1", "id2", "id5", "id9"]
    por_secao = {}
    for r in escolhidos:
        por_secao.setdefault(r.secao, []).append(r.id)
    assert por_secao[Secao.BRASIL] == ["id1", "id2", "id5"]  # 3, na ordem guardada
    assert por_secao[Secao.IA] == ["id9"]
    [req] = pedidos
    assert CHAVE not in str(req.url)
    corpo = json.loads(req.content)
    assert "Notícia 1" in corpo["input"] and "Trecho" not in corpo["input"]


@pytest.mark.parametrize("status", [429, 500])
def test_seletor_com_falha_devolve_none(status):
    seletor = _seletor(lambda r: httpx.Response(status))
    assert seletor.escolher([_registro(1, SABADO)]) is None


def test_seletor_sem_registros_nao_chama_o_modelo():
    pedidos: list[httpx.Request] = []
    seletor = _seletor(lambda r: _resposta([]), pedidos)
    assert seletor.escolher([]) == []
    assert pedidos == []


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
    assert (
        linha_semana(_indicador()) == "Dólar comercial (venda): R$ 5,61 (30/11) → R$ 5,69 (04/12)"
    )
    selic = _indicador(nome="Selic meta", unidade="% a.a.", valor=13.75, valor_inicio_semana=13.75)
    assert linha_semana(selic) == "Selic meta: 13,75 % a.a. (30/11) → 13,75 % a.a. (04/12)"
    assert linha_semana(_indicador(mensal=True)) is None  # IPCA não entra
    assert linha_semana(_indicador(inicio_semana=None, valor_inicio_semana=None)) is None


# --- Edição de domingo ----------------------------------------------------------------


class SeletorFalso:
    def __init__(self, resultado):
        self.resultado = resultado
        self.recebidos = None

    def escolher(self, registros):
        self.recebidos = registros
        return self.resultado if self.resultado is None else registros[: self.resultado]


def _estado_com_semana():
    estado = Estado()
    estado.semana = [_registro(n, date(2026, 12, n)) for n in range(1, 4)]
    return estado


def test_domingo_tem_o_bloco_da_semana_no_fim():
    coleta = ResultadoColeta(itens=[_item(7)], indicadores=[_indicador()])
    seletor = SeletorFalso(2)
    edicao = gerar_edicao(
        coleta, _estado_com_semana(), ResumidorSemResumo(), DOMINGO, seletor_semana=seletor
    )
    texto = chr(10).join(edicao.mensagens)
    assert "*A semana (30/11 a 05/12)*" in texto
    assert texto.index("*Brasil*") < texto.index("*A semana")
    assert "• *Notícia 1*" in texto and "• *Notícia 2*" in texto and "Notícia 3*" not in texto
    assert "R$ 5,61 (30/11) → R$ 5,69 (04/12)" in texto
    assert [r.id for r in seletor.recebidos] == ["id1", "id2", "id3"]


def test_dia_de_semana_nao_tem_o_bloco():
    seletor = SeletorFalso(2)
    edicao = gerar_edicao(
        ResultadoColeta(itens=[_item(7)]),
        _estado_com_semana(),
        ResumidorSemResumo(),
        SABADO,
        seletor_semana=seletor,
    )
    assert "A semana" not in chr(10).join(edicao.mensagens)
    assert seletor.recebidos is None


def test_seletor_indisponivel_mostra_aviso_e_mantem_a_economia():
    coleta = ResultadoColeta(itens=[_item(7)], indicadores=[_indicador()])
    edicao = gerar_edicao(
        coleta,
        _estado_com_semana(),
        ResumidorSemResumo(),
        DOMINGO,
        seletor_semana=SeletorFalso(None),
    )
    texto = chr(10).join(edicao.mensagens)
    assert "_Destaques da semana indisponíveis hoje_" in texto
    assert "R$ 5,61 (30/11) → R$ 5,69 (04/12)" in texto
