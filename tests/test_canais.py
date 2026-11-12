"""Canais testados com httpx.MockTransport: nenhuma requisição sai da máquina.

Segredos fictícios, mas com formato parecido com os reais, para provar que
eles não vazam em mensagens de erro.
"""

import io
import json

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
