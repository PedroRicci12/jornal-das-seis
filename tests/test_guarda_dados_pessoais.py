"""Guarda de dados pessoais: valores fictícios, nenhum git real."""

import pytest
from pydantic import SecretStr

from jornal_das_seis.config import Config
from jornal_das_seis.privacidade import (
    alvos_da_config,
    executar_guarda,
    procurar_em_diff,
    procurar_em_log,
    procurar_em_texto,
)

TELEFONE = "+5511912345678"
CHAT_ID = "987654321"
TOKEN = "123456:ABC-fake-token"


def _config(**valores) -> Config:
    return Config(_env_file=None, **{k: SecretStr(v) for k, v in valores.items()})


@pytest.fixture
def alvos():
    return alvos_da_config(
        _config(callmebot_phone=TELEFONE, telegram_chat_id=CHAT_ID, telegram_bot_token=TOKEN)
    )


# --- variantes ----------------------------------------------------------------


def test_telefone_gera_variantes_comuns(alvos):
    variantes = alvos["CALLMEBOT_PHONE"]
    for forma in (TELEFONE, "%2B5511912345678", "5511912345678", "11912345678", "11 91234-5678"):
        assert forma in variantes


def test_token_inclui_forma_url_encoded(alvos):
    assert "123456%3AABC-fake-token" in alvos["TELEGRAM_BOT_TOKEN"]


def test_fontes_privadas_viram_alvos_pelo_rotulo():
    from jornal_das_seis.fontes import Fonte
    from jornal_das_seis.privacidade import alvos_das_fontes_privadas

    privada = Fonte(
        secao="cidades",
        nome="Prefeitura de Vila Inventada",
        cidade="Vila Inventada",
        tipo="rss",
        url="https://www.vilainventada.example/feed/",
        modo="titulo",
        idioma="pt",
        privada=True,
        rotulo="cidade 1",
    )
    alvos = alvos_das_fontes_privadas([privada])

    assert list(alvos) == ["cidade 1"]  # o rótulo, nunca o nome
    assert procurar_em_texto("notícia de Vila Inventada", alvos) == ["cidade 1"]
    assert procurar_em_texto("ver vilainventada.example", alvos) == ["cidade 1"]


def test_variaveis_vazias_sao_ignoradas():
    assert alvos_da_config(_config()) == {}


# --- busca ---------------------------------------------------------------------


@pytest.mark.parametrize(
    "texto", ["meu zap: 11 91234-5678", "chat=987654321", "x=%2B5511912345678"]
)
def test_texto_com_dado_pessoal_e_detectado(alvos, texto):
    assert procurar_em_texto(texto, alvos)


def test_texto_limpo_nao_gera_achado(alvos):
    assert procurar_em_texto("CALLMEBOT_PHONE=\nTELEGRAM_CHAT_ID=\n", alvos) == []


def test_diff_so_considera_linhas_adicionadas(alvos):
    diff = (
        "diff --git a/config.txt b/config.txt\n"
        "--- a/config.txt\n"
        "+++ b/config.txt\n"
        "-chat antigo 987654321\n"  # removido: não é vazamento novo
        "+chat novo vazio\n"
        "diff --git a/notas.md b/notas.md\n"
        "+++ b/notas.md\n"
        "+ligar para 11 91234-5678\n"
    )
    assert procurar_em_diff(diff, alvos) == [("CALLMEBOT_PHONE", "notas.md")]


def test_log_aponta_o_commit(alvos):
    log = (
        "COMMIT aaaaaaaa11111111\n"
        "feat: limpo\n"
        "+linha normal\n"
        "COMMIT bbbbbbbb22222222\n"
        "docs: notas\n"
        f"+token {TOKEN}\n"
    )
    assert procurar_em_log(log, alvos) == [("TELEGRAM_BOT_TOKEN", "bbbbbbbb")]


# --- execução e saída ------------------------------------------------------------


def _fake_git(saida: str):
    def executar(*args: str) -> str:
        return saida

    return executar


def test_guarda_bloqueia_e_nunca_imprime_o_valor(alvos, capsys):
    diff = "diff --git a/a.txt b/a.txt\n+++ b/a.txt\n+" + CHAT_ID + "\n"
    codigo = executar_guarda("staged", alvos, git=_fake_git(diff))

    saida = capsys.readouterr()
    texto = saida.out + saida.err
    assert codigo == 1
    assert "TELEGRAM_CHAT_ID" in texto and "a.txt" in texto
    for valor in (TELEFONE, CHAT_ID, TOKEN):
        assert valor not in texto


def test_guarda_passa_quando_nao_ha_dado_pessoal(alvos):
    diff = "diff --git a/a.txt b/a.txt\n+++ b/a.txt\n+nada aqui\n"
    assert executar_guarda("staged", alvos, git=_fake_git(diff)) == 0


def test_guarda_confere_mensagem_de_commit(alvos, tmp_path):
    msg = tmp_path / "COMMIT_EDITMSG"
    msg.write_text(f"fix: send to {CHAT_ID}\n", encoding="utf-8")
    assert executar_guarda("mensagem", alvos, arquivo=msg) == 1


def test_sem_env_a_guarda_nao_bloqueia(capsys):
    assert executar_guarda("staged", {}, git=_fake_git("+qualquer coisa")) == 0
    assert "nada a conferir" in capsys.readouterr().out
