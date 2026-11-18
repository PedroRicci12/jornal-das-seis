"""Arquivo de diagnóstico do `enviar --diagnostico` (motivo do 403, 15/11).

O corpo da resposta do CallMeBot ecoa o telefone: ele vai para um arquivo
local, redigido, e NUNCA para o log (que é público no Actions).
"""

import logging
from datetime import datetime

from jornal_das_seis.canais.base import ErroDeEnvio
from jornal_das_seis.envio import gravador_de_diagnostico

ALVOS = {"CALLMEBOT_PHONE": {"5511999998888", "+5511999998888"}}
AGORA = datetime(2026, 11, 16, 6, 20, 0)


def test_grava_uma_linha_por_recusa_com_o_corpo_redigido(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    arquivo = tmp_path / "diag.txt"
    gravar = gravador_de_diagnostico(arquivo, ALVOS, relogio=lambda: AGORA)

    corpo = "<p>Message to: +5511999998888</p> <p>limite atingido</p>"
    gravar("whatsapp", "5/6", ErroDeEnvio("whatsapp: HTTP 403", detalhe=corpo, status=403))
    gravar("whatsapp", "5/6", ErroDeEnvio("whatsapp: HTTP 403", detalhe=None, status=403))

    linhas = arquivo.read_text(encoding="utf-8").splitlines()
    assert len(linhas) == 2
    assert linhas[0].startswith("2026-11-16 06:20:00 whatsapp parte 5/6 HTTP 403: ")
    assert "limite atingido" in linhas[0]
    assert "5511999998888" not in arquivo.read_text(encoding="utf-8")
    assert "***" in linhas[0]
    assert linhas[1].endswith("(sem corpo)")
    assert "limite atingido" not in caplog.text  # o corpo não vai para o log


def test_corpo_com_quebras_de_linha_vira_uma_linha_so(tmp_path):
    arquivo = tmp_path / "diag.txt"
    gravar = gravador_de_diagnostico(arquivo, ALVOS, relogio=lambda: AGORA)
    gravar("whatsapp", "1/2", ErroDeEnvio("x", detalhe="a\nb\r\nc", status=403))
    assert arquivo.read_text(encoding="utf-8").splitlines() == [
        "2026-11-16 06:20:00 whatsapp parte 1/2 HTTP 403: a b c"
    ]


def test_sem_recusa_nenhum_arquivo_e_criado(tmp_path):
    arquivo = tmp_path / "diag.txt"
    gravador_de_diagnostico(arquivo, ALVOS)
    assert not arquivo.exists()


def test_falha_ao_gravar_nao_derruba_a_entrega(tmp_path, caplog):
    gravar = gravador_de_diagnostico(tmp_path, ALVOS)  # é uma pasta: open() falha
    gravar("whatsapp", "1/2", ErroDeEnvio("x", detalhe="+5511999998888", status=403))
    assert "diagnóstico" in caplog.text
    assert "5511999998888" not in caplog.text


def test_grava_o_texto_recusado_redigido_numa_linha(tmp_path):
    arquivo = tmp_path / "diag.txt"
    gravar = gravador_de_diagnostico(arquivo, ALVOS, relogio=lambda: AGORA)
    texto = "*Economia*\nDólar: 5,79 R$ (17/11)\nfale com +5511999998888"
    gravar("whatsapp", "2/3", ErroDeEnvio("x", detalhe="corpo", status=403), texto)

    [linha_erro, linha_texto] = arquivo.read_text(encoding="utf-8").splitlines()
    assert linha_erro.endswith("HTTP 403: corpo")
    assert linha_texto.startswith("    texto recusado: *Economia* ⏎ Dólar: 5,79 R$ (17/11) ⏎ ")
    assert "5511999998888" not in linha_texto


def test_texto_recusado_nao_vai_para_o_log(tmp_path, caplog):
    caplog.set_level(logging.DEBUG)
    gravar = gravador_de_diagnostico(tmp_path / "d.txt", ALVOS, relogio=lambda: AGORA)
    gravar("whatsapp", "2/3", ErroDeEnvio("x", status=403), "título secreto")
    assert "título secreto" not in caplog.text
