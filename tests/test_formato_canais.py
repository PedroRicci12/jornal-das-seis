"""Limites por canal e conversão da formatação do WhatsApp para HTML do Telegram (D-032)."""

import io

from jornal_das_seis.canais.callmebot import CanalCallMeBot
from jornal_das_seis.canais.console import CanalConsole
from jornal_das_seis.canais.telegram import LIMITE_TELEGRAM, CanalTelegram
from jornal_das_seis.montagem import LIMITE_MENSAGEM, para_html


def test_limites_por_canal():
    assert CanalCallMeBot.limite_caracteres == LIMITE_MENSAGEM == 640  # D-041
    assert CanalTelegram.limite_caracteres == LIMITE_TELEGRAM == 4096
    assert CanalConsole(io.StringIO()).limite_caracteres is None


def test_negrito_e_italico_viram_tags():
    assert para_html("*Jornal das Seis* · _(sem resumo)_") == (
        "<b>Jornal das Seis</b> · <i>(sem resumo)</i>"
    )


def test_caracteres_especiais_sao_escapados_antes_das_tags():
    assert para_html("• *P&G < Apple > tudo*") == "• <b>P&amp;G &lt; Apple &gt; tudo</b>"


def test_links_e_asteriscos_soltos_nao_viram_tags():
    texto = "Nota 5 * 3\nhttps://x.example/a_b_c?x=1&y=2"
    assert para_html(texto) == "Nota 5 * 3\nhttps://x.example/a_b_c?x=1&amp;y=2"


def test_varias_linhas_com_negrito():
    entrada = "*IA*\n• *Título um*\nhttps://x.example/1"
    assert para_html(entrada) == "<b>IA</b>\n• <b>Título um</b>\nhttps://x.example/1"
