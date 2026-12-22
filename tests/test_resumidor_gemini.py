"""ResumidorGemini com MockTransport (nunca rede). Respostas no formato real da
Interactions API, observado em 11/11/2026: texto em steps[type=model_output]."""

import io
import json
import logging

import httpx
import pytest
from pydantic import SecretStr

from jornal_das_seis.log import configurar_logs
from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.resumidores.gemini import ResumidorGemini

CHAVE = "chave-ficticia-gemini-0123456789"


def _item(
    n,
    # Mais de 150 caracteres: trecho curto em português não vai ao LLM (D-048).
    trecho="A prefeitura de Vila Exemplo inaugurou uma biblioteca com 3 mil livros. "
    "O prédio fica no centro, abre de segunda a sábado e tem salas de estudo, "
    "computadores e um espaço para crianças.",
    modo="resumo",
):
    return Item(
        id=f"id{n}",
        secao=Secao.BRASIL,
        fonte="Agência X",
        titulo=f"Biblioteca {n} é inaugurada",
        link=f"https://x.example/{n}",
        trecho=trecho if modo == "resumo" else "",
        modo=modo,
    )


def _resposta(itens: list[dict], status=200, uso=(50, 40)) -> httpx.Response:
    corpo = {
        "status": "completed",
        "model": "gemini-3.5-flash-lite",
        "steps": [
            {"type": "thought", "signature": "abc"},
            {
                "type": "model_output",
                "content": [{"type": "text", "text": json.dumps({"itens": itens})}],
            },
        ],
        "usage": {
            "total_input_tokens": uso[0],
            "total_output_tokens": uso[1],
            "total_tokens": sum(uso),
        },
    }
    return httpx.Response(status, json=corpo)


def _resumidor(handler, pedidos: list | None = None, **kw) -> ResumidorGemini:
    def registrar(request):
        if pedidos is not None:
            pedidos.append(request)
        return handler(request)

    cliente = httpx.Client(transport=httpx.MockTransport(registrar))
    return ResumidorGemini(SecretStr(CHAVE), cliente, **kw)


FIEL = "Vila Exemplo inaugura biblioteca com 3 mil livros."


def test_requisicao_tem_chave_no_cabecalho_schema_e_so_itens_resumo():
    pedidos: list[httpx.Request] = []
    r = _resumidor(lambda req: _resposta([{"id": "id1", "resumo": FIEL}]), pedidos)
    r.resumir([_item(1), _item(2, modo="titulo")])

    [req] = pedidos
    assert req.headers["x-goog-api-key"] == CHAVE
    assert CHAVE not in str(req.url)
    assert req.headers["api-revision"] == "2026-05-20"
    corpo = json.loads(req.content)
    assert corpo["model"] == "gemini-3.5-flash-lite"
    assert corpo["response_format"]["mime_type"] == "application/json"
    assert "itens" in corpo["response_format"]["schema"]["properties"]
    # D-010: item do modo título nunca vai ao LLM
    assert "id2" not in corpo["input"] and "id1" in corpo["input"]


def test_resumo_valido_vira_com_resumo():
    r = _resumidor(lambda req: _resposta([{"id": "id1", "resumo": FIEL}]))
    [resumo] = r.resumir([_item(1)])
    assert resumo.com_resumo and resumo.texto == FIEL and resumo.item_id == "id1"


def test_um_resumo_por_item_na_ordem_mesmo_sem_llm_para_titulo():
    r = _resumidor(lambda req: _resposta([{"id": "id1", "resumo": FIEL}]))
    resumos = r.resumir([_item(1), _item(2, modo="titulo")])
    assert [x.item_id for x in resumos] == ["id1", "id2"]
    assert resumos[1].com_resumo is False


def test_item_reprovado_pela_fidelidade_volta_ao_trecho():
    inventado = "Vila Exemplo inaugura biblioteca com 5 mil livros."  # número inventado
    r = _resumidor(lambda req: _resposta([{"id": "id1", "resumo": inventado}]))
    [resumo] = r.resumir([_item(1)])
    assert not resumo.com_resumo and "3 mil" in resumo.texto
    assert any("número" in m for m in r.metricas.motivos)


def test_item_ausente_null_ou_id_inventado_volta_ao_trecho():
    r = _resumidor(
        lambda req: _resposta(
            [
                {"id": "id1", "resumo": None},
                {"id": "inventado", "resumo": FIEL},
            ]
        )
    )
    resumos = r.resumir([_item(1), _item(2)])
    assert [x.com_resumo for x in resumos] == [False, False]
    assert r.metricas.sem_resumo == 2


def test_resumo_maior_que_o_limite_volta_ao_trecho():
    r = _resumidor(lambda req: _resposta([{"id": "id1", "resumo": FIEL}]), limite=20)
    [resumo] = r.resumir([_item(1)])
    assert not resumo.com_resumo


def test_cota_esgotada_429_nao_derruba_e_registra():
    r = _resumidor(
        lambda req: httpx.Response(429, json={"error": {"status": "RESOURCE_EXHAUSTED"}})
    )
    resumos = r.resumir([_item(1), _item(2)])
    assert all(not x.com_resumo for x in resumos)
    assert "cota esgotada (HTTP 429)" in r.metricas.motivos


def test_erros_de_servidor_rede_e_json_invalido_nao_derrubam():
    casos = [
        lambda req: httpx.Response(500),
        lambda req: (_ for _ in ()).throw(httpx.ReadTimeout("t", request=req)),
        lambda req: httpx.Response(
            200,
            json={
                "steps": [
                    {"type": "model_output", "content": [{"type": "text", "text": "não é json"}]}
                ]
            },
        ),
    ]
    for handler in casos:
        r = _resumidor(handler, esperar=lambda s: None)
        [resumo] = r.resumir([_item(1)])
        assert not resumo.com_resumo
        assert CHAVE not in " ".join(r.metricas.motivos)


def test_lote_dividido_acima_do_maximo_e_metricas_somadas():
    pedidos: list[httpx.Request] = []

    def handler(req):
        ids = [
            i["id"]
            for i in json.loads(json.loads(req.content)["input"].split("Itens (JSON):\n", 1)[1])
        ]
        return _resposta([{"id": i, "resumo": FIEL} for i in ids], uso=(100, 50))

    r = _resumidor(handler, pedidos, lote=2)
    resumos = r.resumir([_item(n) for n in range(5)])
    assert len(pedidos) == 3  # 2 + 2 + 1
    assert all(x.com_resumo for x in resumos)
    m = r.metricas
    assert (m.requisicoes, m.tokens_entrada, m.tokens_saida, m.resumidos) == (3, 300, 150, 5)


def test_nada_a_resumir_nao_faz_requisicao():
    pedidos: list[httpx.Request] = []
    r = _resumidor(lambda req: _resposta([]), pedidos)
    assert r.resumir([_item(1, modo="titulo")])[0].com_resumo is False
    assert pedidos == []


def test_chave_nunca_aparece_no_log():
    raiz = logging.getLogger()
    antes = raiz.handlers[:], raiz.level
    buffer = io.StringIO()
    try:
        configurar_logs([CHAVE], stream=buffer)
        logging.getLogger("httpx").setLevel(logging.DEBUG)
        _resumidor(lambda req: httpx.Response(429)).resumir([_item(1)])
    finally:
        raiz.handlers, nivel = antes
        raiz.setLevel(nivel)
        logging.getLogger("httpx").setLevel(logging.WARNING)
    assert CHAVE not in buffer.getvalue()


def test_motivo_da_falha_vai_para_o_log_sem_a_chave(caplog):
    caplog.set_level(logging.INFO, logger="jornal_das_seis.resumo")
    _resumidor(lambda req: httpx.Response(429)).resumir([_item(1)])
    assert "cota esgotada (HTTP 429)" in caplog.text
    assert CHAVE not in caplog.text


# --- D-041: nova tentativa em erro temporário (21/11: HTTP 503 deixou 10 sem resumo) ---


def _sequencia(*respostas):
    """Handler que devolve as respostas na ordem (exceção = falha de rede)."""
    fila = list(respostas)

    def handler(request):
        resposta = fila.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta

    return handler


def test_503_e_depois_200_resume_depois_de_30_s():
    esperas: list[float] = []
    r = _resumidor(
        _sequencia(httpx.Response(503), _resposta([{"id": "id1", "resumo": FIEL}])),
        esperar=esperas.append,
    )
    [resumo] = r.resumir([_item(1)])
    assert resumo.com_resumo
    assert esperas == [30]
    assert r.metricas.requisicoes == 2


def test_503_duas_vezes_fica_sem_resumo(caplog):
    caplog.set_level(logging.INFO, logger="jornal_das_seis")
    esperas: list[float] = []
    r = _resumidor(_sequencia(httpx.Response(503), httpx.Response(503)), esperar=esperas.append)
    [resumo] = r.resumir([_item(1)])
    assert not resumo.com_resumo
    assert esperas == [30]
    assert "HTTP 503" in r.metricas.motivos
    assert "nova tentativa 1/1 em 30 s (HTTP 503)" in caplog.text
    assert CHAVE not in caplog.text


def test_429_nao_tenta_de_novo():
    esperas: list[float] = []
    pedidos: list = []
    r = _resumidor(lambda req: httpx.Response(429), pedidos, esperar=esperas.append)
    r.resumir([_item(1)])
    assert esperas == [] and len(pedidos) == 1


def test_falha_de_rede_e_depois_200_resume():
    r = _resumidor(
        _sequencia(httpx.ConnectError("x"), _resposta([{"id": "id1", "resumo": FIEL}])),
        esperar=lambda s: None,
    )
    [resumo] = r.resumir([_item(1)])
    assert resumo.com_resumo


# --- 02/12: o Gemini escreveu entidades HTML ("cria&ccedil;&atilde;o", "Eun&iacute;cio") ---


def test_entidades_html_no_resumo_sao_decodificadas_antes_das_checagens():
    com_entidades = (
        "Vila Exemplo inaugura biblioteca com 3 mil livros; a inaugura&ccedil;&atilde;o foi ontem."
    )
    r = _resumidor(lambda req: _resposta([{"id": "id1", "resumo": com_entidades}]))
    [resumo] = r.resumir([_item(1)])
    assert resumo.com_resumo
    assert (
        resumo.texto
        == "Vila Exemplo inaugura biblioteca com 3 mil livros; a inauguração foi ontem."
    )


@pytest.mark.parametrize("texto", ["null", " NULL. ", "None", "", "  "])
def test_null_escrito_como_texto_conta_como_sem_resumo(texto):
    # Avaliação de 22/12: o modelo devolveu a string "null", e as checagens aprovaram.
    r = _resumidor(lambda req: _resposta([{"id": "id1", "resumo": texto}]))
    [resumo] = r.resumir([_item(1)])
    assert not resumo.com_resumo
    assert r.metricas.motivos == ["modelo devolveu null"]
