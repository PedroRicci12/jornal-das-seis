"""Nenhum segredo pode aparecer em log, nem em forma URL-encoded."""

import io
import logging

import pytest
from pydantic import SecretStr

from jornal_das_seis.config import Config
from jornal_das_seis.log import Redator, configurar_logs
from jornal_das_seis.privacidade import alvos_da_config, redigir_com_alvos

TELEFONE = "+5511900000000"
APIKEY = "1234567"
TOKEN = "123456:ABC-fake-token"


@pytest.fixture
def saida_de_log():
    """Configura os logs do projeto escrevendo num buffer e desfaz no final."""
    raiz = logging.getLogger()
    handlers_antes = raiz.handlers[:]
    nivel_antes = raiz.level
    buffer = io.StringIO()
    configurar_logs([TELEFONE, APIKEY, TOKEN], stream=buffer)
    yield buffer
    raiz.handlers = handlers_antes
    raiz.setLevel(nivel_antes)


@pytest.mark.parametrize(
    "vazamento",
    [
        TELEFONE,  # cru
        "%2B5511900000000",  # URL-encoded (como aparece na query string)
        TOKEN,
        "123456%3AABC-fake-token",  # token com ":" codificado
        APIKEY,
    ],
)
def test_redator_remove_cada_forma_do_segredo(vazamento):
    redator = Redator([TELEFONE, APIKEY, TOKEN])
    assert vazamento not in redator.redigir(f"GET https://x/?v={vazamento}&z=1")
    assert "***" in redator.redigir(vazamento)


def test_redator_ignora_segredos_vazios():
    redator = Redator(["", APIKEY])
    assert redator.redigir("texto normal") == "texto normal"


def test_log_com_argumentos_e_redigido(saida_de_log):
    logging.getLogger("jornal_das_seis.qualquer").info(
        "enviando para %s com chave %s", "%2B5511900000000", APIKEY
    )
    texto = saida_de_log.getvalue()
    assert "%2B5511900000000" not in texto
    assert APIKEY not in texto
    assert "enviando para ***" in texto


def test_traceback_no_log_e_redigido(saida_de_log):
    try:
        raise RuntimeError(f"falhou em https://api.telegram.org/bot{TOKEN}/sendMessage")
    except RuntimeError:
        logging.getLogger("jornal_das_seis").exception("erro inesperado")

    texto = saida_de_log.getvalue()
    assert TOKEN not in texto
    assert "RuntimeError" in texto


def test_httpx_fica_em_warning(saida_de_log):
    # O httpx registra a URL completa de cada requisição em nível INFO.
    logging.getLogger("httpx").info("HTTP Request: GET https://api.callmebot.com/...")
    assert logging.getLogger("httpx").getEffectiveLevel() == logging.WARNING
    assert logging.getLogger("httpcore").getEffectiveLevel() == logging.WARNING
    assert "HTTP Request" not in saida_de_log.getvalue()


def test_resposta_mostrada_e_redigida_com_todas_as_variantes():
    # Simula um corpo de resposta que ecoa o telefone em formato "humano".
    alvos = alvos_da_config(
        Config(_env_file=None, callmebot_phone=SecretStr(TELEFONE), callmebot_apikey=APIKEY)
    )
    corpo = f"Mensagem enviada para 11 90000-0000 (chave {APIKEY})"

    redigido = redigir_com_alvos(corpo, alvos)

    assert "90000-0000" not in redigido
    assert APIKEY not in redigido
    assert redigido.startswith("Mensagem enviada para ***")


def test_config_nao_expoe_segredos_no_repr(monkeypatch):
    monkeypatch.setenv("CALLMEBOT_PHONE", TELEFONE)
    monkeypatch.setenv("CALLMEBOT_APIKEY", APIKEY)
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", TOKEN)

    # _env_file=None: o teste nunca lê o .env real do desenvolvedor.
    config = Config(_env_file=None)

    assert config.callmebot_phone.get_secret_value() == TELEFONE
    for texto in (repr(config), str(config)):
        for segredo in (TELEFONE, APIKEY, TOKEN):
            assert segredo not in texto
    assert set(config.segredos()) == {TELEFONE, APIKEY, TOKEN}
