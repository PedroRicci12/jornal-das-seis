"""Canais testados com httpx.MockTransport: nenhuma requisição sai da máquina.

Segredos fictícios, mas com formato parecido com os reais, para provar que
eles não vazam em mensagens de erro.
"""

import io
import json
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from jornal_das_seis.canais.base import Canal, ErroDeEnvio
from jornal_das_seis.canais.callmebot import CanalCallMeBot
from jornal_das_seis.canais.console import CanalConsole
from jornal_das_seis.canais.telegram import CanalTelegram

TELEFONE = "+5511900000000"
APIKEY = "1234567"
TOKEN = "123456:ABC-fake-token"
CHAT_ID = "987654321"


def _cliente(handler) -> httpx.Client:
    return httpx.Client(transport=httpx.MockTransport(handler))


def _callmebot(handler) -> CanalCallMeBot:
    return CanalCallMeBot(SecretStr(TELEFONE), SecretStr(APIKEY), _cliente(handler))


def _telegram(handler) -> CanalTelegram:
    return CanalTelegram(SecretStr(TOKEN), SecretStr(CHAT_ID), _cliente(handler))


def _sem_segredos(texto: str) -> None:
    for segredo in (TELEFONE, "%2B5511900000000", APIKEY, TOKEN, CHAT_ID):
        assert segredo not in texto


# --- CallMeBot ---------------------------------------------------------------


def test_callmebot_monta_a_requisicao():
    capturado = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado["request"] = request
        return httpx.Response(200, text="Message queued")

    resultado = _callmebot(handler).enviar("Olá *mundo*")

    req = capturado["request"]
    assert req.method == "GET"
    assert req.url.host == "api.callmebot.com"
    assert req.url.path == "/whatsapp.php"
    assert req.url.params["phone"] == TELEFONE
    assert req.url.params["apikey"] == APIKEY
    assert req.url.params["text"] == "Olá *mundo*"
    assert resultado.canal == "whatsapp"


def test_callmebot_guarda_o_corpo_da_resposta_truncado():
    corpo = "Message queued. " * 50  # 800 caracteres
    resultado = _callmebot(lambda request: httpx.Response(200, text=corpo)).enviar("oi")

    assert resultado.detalhe == corpo[:300]


def test_callmebot_http_de_erro_vira_erro_de_envio_sem_segredos():
    canal = _callmebot(lambda request: httpx.Response(500, text="erro"))

    with pytest.raises(ErroDeEnvio) as exc:
        canal.enviar("teste")

    assert "500" in str(exc.value)
    _sem_segredos(str(exc.value))


def test_callmebot_falha_de_rede_nao_encadeia_excecao_com_url():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("falhou", request=request)

    with pytest.raises(ErroDeEnvio) as exc:
        _callmebot(handler).enviar("teste")

    _sem_segredos(str(exc.value))
    # "raise ... from None": a exceção original do httpx (que traz a URL com a
    # chave) não aparece no traceback.
    assert exc.value.__cause__ is None
    assert exc.value.__suppress_context__ is True


# --- Telegram ----------------------------------------------------------------


def test_telegram_monta_a_requisicao():
    capturado = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado["request"] = request
        return httpx.Response(200, json={"ok": True, "result": {}})

    resultado = _telegram(handler).enviar("Olá")

    req = capturado["request"]
    assert req.method == "POST"
    assert req.url.host == "api.telegram.org"
    assert req.url.path == f"/bot{TOKEN}/sendMessage"
    assert json.loads(req.content) == {"chat_id": CHAT_ID, "text": "Olá", "parse_mode": "HTML"}
    assert resultado.canal == "telegram"


def test_telegram_resposta_ok_false_vira_erro_com_descricao_sem_segredos():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(400, json={"ok": False, "description": "Bad Request: chat not found"})

    with pytest.raises(ErroDeEnvio) as exc:
        _telegram(handler).enviar("teste")

    assert "chat not found" in str(exc.value)
    _sem_segredos(str(exc.value))


def test_telegram_falha_de_rede_nao_encadeia_excecao_com_url():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timeout", request=request)

    with pytest.raises(ErroDeEnvio) as exc:
        _telegram(handler).enviar("teste")

    _sem_segredos(str(exc.value))
    assert exc.value.__cause__ is None
    assert exc.value.__suppress_context__ is True


# --- Console e interface -----------------------------------------------------


def test_console_escreve_o_texto():
    saida = io.StringIO()
    resultado = CanalConsole(saida).enviar("edição de teste")

    assert "edição de teste" in saida.getvalue()
    assert resultado.canal == "console"


def test_todos_os_canais_cumprem_a_interface():
    def handler(request):
        return httpx.Response(200)

    for canal in (CanalConsole(io.StringIO()), _callmebot(handler), _telegram(handler)):
        assert isinstance(canal, Canal)


# --- diagnóstico do 403 (12/11): o corpo do erro fica guardado, fora da mensagem ---


def test_callmebot_erro_guarda_o_corpo_mas_nao_o_coloca_na_mensagem():
    corpo = f"<p>Message to: {TELEFONE}<p>Error: too many messages. Try again later."
    canal = _callmebot(lambda request: httpx.Response(403, text=corpo))

    with pytest.raises(ErroDeEnvio) as exc:
        canal.enviar("teste")

    assert str(exc.value) == "whatsapp: HTTP 403"  # a mensagem continua limpa
    assert "too many messages" in exc.value.detalhe  # o corpo fica só no atributo
    assert len(exc.value.detalhe) <= 300


def test_resposta_de_erro_mostrada_no_teste_sai_redigida():
    from jornal_das_seis.__main__ import _detalhe_redigido
    from jornal_das_seis.config import Config

    config = Config(
        _env_file=None, callmebot_phone=SecretStr(TELEFONE), callmebot_apikey=SecretStr(APIKEY)
    )
    erro = ErroDeEnvio(
        "whatsapp: HTTP 403", detalhe=f"<p>Message to: {TELEFONE}<p>apikey {APIKEY} blocked"
    )
    texto = _detalhe_redigido(erro, config)
    assert TELEFONE not in texto and APIKEY not in texto and "blocked" in texto


# --- D-036: o filtro do CallMeBot barra "$ (" com HTTP 403 (sondas de 18/11) -------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Dólar: 5,79 R$ (17/11/2026)", "Dólar: 5,79 R$ – (17/11/2026)"),
        ("R$ (17)", "R$ – (17)"),
        ("custa US$(3)", "custa US$ – (3)"),
        ("variável ${x}", "variável $ – {x}"),
    ],
)
def test_protecao_neutraliza_cifrao_seguido_de_parentese_ou_chave(texto, esperado):
    from jornal_das_seis.canais.callmebot import proteger_padroes_barrados

    assert proteger_padroes_barrados(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    ["Dólar: R$ 5,79 (17/11/2026)", "US$ 17,58 bilhões", "texto (comum) sem cifrão", "R$ 5"],
)
def test_protecao_nao_mexe_no_texto_normal(texto):
    from jornal_das_seis.canais.callmebot import proteger_padroes_barrados

    assert proteger_padroes_barrados(texto) == texto


def test_callmebot_envia_o_texto_protegido():
    capturado = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado["texto"] = request.url.params["text"]
        return httpx.Response(200, text="Message queued")

    _callmebot(handler).enviar("Dólar: 5,79 R$ (17/11)")
    assert capturado["texto"] == "Dólar: 5,79 R$ – (17/11)"


# --- D-036 (sonda 11, 18/11): o CallMeBot apaga ' e " retos, mas mantém ’ -----------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Nvidia's revenue", "Nvidia’s revenue"),
        ("Google's AI answers", "Google’s AI answers"),
        ('ele disse "sim" e saiu', "ele disse “sim” e saiu"),
        ('"a" e "b"', "“a” e “b”"),
        ('polegada 5"', "polegada 5”"),
    ],
)
def test_protecao_troca_apostrofo_e_aspas_retos_por_tipograficos(texto, esperado):
    from jornal_das_seis.canais.callmebot import proteger_padroes_barrados

    assert proteger_padroes_barrados(texto) == esperado


def test_protecao_nao_mexe_nos_links():
    from jornal_das_seis.canais.callmebot import proteger_padroes_barrados

    texto = "• *Nvidia's lucro*\nhttps://x.example/a'b?q=\"c\"&v=$(1)\nfim"
    assert proteger_padroes_barrados(texto) == (
        '• *Nvidia’s lucro*\nhttps://x.example/a\'b?q="c"&v=$(1)\nfim'
    )


def test_callmebot_envia_apostrofo_tipografico():
    capturado = {}

    def handler(request: httpx.Request) -> httpx.Response:
        capturado["texto"] = request.url.params["text"]
        return httpx.Response(200, text="Message queued")

    _callmebot(handler).enviar("Nvidia's")
    assert capturado["texto"] == "Nvidia’s"


# --- D-038: HTTP 210 = "na fila" (limite de 16 mensagens a cada 240 min, 18/11) -----

CORPO_210 = (
    f"<p>Message to: {TELEFONE}</p><p>Text to send: oi</p><p>INFO: The messages was added "
    "into the queue. Up to 16 messages per 240 minutes, the messages will be sent "
    "inmediatelly.</p>"
)


def test_callmebot_210_e_aceito_na_fila():
    resultado = _callmebot(lambda request: httpx.Response(210, text=CORPO_210)).enviar("oi")
    assert resultado.na_fila is True
    assert resultado.canal == "whatsapp"


def test_callmebot_200_nao_esta_na_fila():
    resultado = _callmebot(lambda request: httpx.Response(200, text="ok")).enviar("oi")
    assert resultado.na_fila is False


@pytest.mark.parametrize("status", [201, 204, 403, 429, 500])
def test_callmebot_outros_status_continuam_sendo_erro(status):
    with pytest.raises(ErroDeEnvio) as exc:
        _callmebot(lambda request: httpx.Response(status, text="x")).enviar("oi")
    assert exc.value.status == status


# --- D-038 (sondas de 18/11, lidas na fila em 19/11): "’Or (" leva 403 -------------


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Rede D’Or (RDOR3) sobe", "Rede D’Or [RDOR3] sobe"),
        ("Rede D'Or (RDOR3) sobe", "Rede D’Or [RDOR3] sobe"),  # reto vira tipográfico antes
        ("D’OR (x)", "D’OR [x]"),
        ("D’Or – (x)", "D’Or – [x]"),
        ("x’and (y)", "x’and [y]"),  # "and" não foi testado: protegido por precaução
    ],
)
def test_protecao_troca_parenteses_depois_de_apostrofo_or(texto, esperado):
    from jornal_das_seis.canais.callmebot import proteger_padroes_barrados

    assert proteger_padroes_barrados(texto) == esperado


@pytest.mark.parametrize(
    "texto",
    ["D’Ar (x)", "O’Neil or (x)", "D’Or, que (x)", "Or (x)", "maior (teste)", "ouro (RDOR3)"],
)
def test_protecao_nao_mexe_onde_as_sondas_passaram(texto):
    from jornal_das_seis.canais.callmebot import proteger_padroes_barrados

    assert proteger_padroes_barrados(texto) == texto


# --- D-043 (25/11): sem cota, o CallMeBot responde 200 com "Message not sent" --------

# Corpo real da sonda de 25/11, com telefone fictício no lugar do verdadeiro.
CORPO_SEM_COTA = (Path(__file__).parent / "fixtures" / "callmebot" / "sem_cota.html").read_text(
    encoding="utf-8"
)


def test_callmebot_200_com_message_not_sent_vira_erro_sem_segredos():
    with pytest.raises(ErroDeEnvio) as exc:
        _callmebot(lambda request: httpx.Response(200, text=CORPO_SEM_COTA)).enviar("oi")
    assert str(exc.value) == "whatsapp: sem cota no CallMeBot (mensagem não enviada)"
    assert exc.value.status is None
    _sem_segredos(str(exc.value))
    _sem_segredos(repr(exc.value))


def test_callmebot_aviso_de_0_restantes_sozinho_nao_e_erro():
    # Em 25/11 a parte 1 chegou com "You have 0 messages left": a última da cota.
    corpo = '<p style="color:red">You have <b>0</b> messages left.</p>'
    resultado = _callmebot(lambda request: httpx.Response(200, text=corpo)).enviar("oi")
    assert resultado.canal == "whatsapp"
