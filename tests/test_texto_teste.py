from datetime import datetime

import pytest

from jornal_das_seis.__main__ import main
from jornal_das_seis.texto_teste import MINIMO, gerar_texto_teste, tamanho_na_url

AGORA = datetime(2026, 11, 9, 10, 30)


@pytest.mark.parametrize("tamanho", [50, 500, 4000, 8000])
def test_tem_exatamente_o_tamanho_pedido(tamanho):
    assert len(gerar_texto_teste(tamanho, AGORA)) == tamanho


def test_termina_com_marcador_de_fim():
    assert gerar_texto_teste(2000, AGORA).endswith("[FIM 2000]")


def test_marcadores_terminam_na_posicao_que_indicam():
    texto = gerar_texto_teste(4000, AGORA)
    for posicao in (500, 1000, 1500, 2000, 2500, 3000, 3500):
        marcador = f"[{posicao:04d}]"
        # o marcador [0500] ocupa os caracteres 495 a 500
        assert texto[posicao - len(marcador) : posicao] == marcador


def test_tem_acentos_como_uma_edicao_real():
    texto = gerar_texto_teste(500, AGORA)
    for letra in ("ç", "ã", "é", "ô"):
        assert letra in texto


def test_acentos_ocupam_mais_espaco_na_url():
    texto = gerar_texto_teste(1000, AGORA)
    assert tamanho_na_url(texto) > len(texto)
    assert tamanho_na_url("abc") == 3


def test_recusa_tamanho_abaixo_do_minimo():
    with pytest.raises(ValueError):
        gerar_texto_teste(MINIMO - 1, AGORA)


@pytest.mark.parametrize("valor", ["10", "abc"])
def test_cli_recusa_tamanho_invalido_com_mensagem_de_uso(valor, capsys):
    # O argparse valida antes de qualquer configuração ou rede.
    with pytest.raises(SystemExit) as exc:
        main(["enviar-teste", "--tamanho", valor])

    assert exc.value.code == 2
    assert "--tamanho" in capsys.readouterr().err


# --- dia 5: texto só ASCII, para separar limite em caracteres de limite em bytes ---


@pytest.mark.parametrize("tamanho", [50, 1000])
def test_texto_ascii_tem_1_byte_por_caractere(tamanho):
    texto = gerar_texto_teste(tamanho, AGORA, ascii_puro=True)
    assert len(texto) == tamanho
    assert texto.isascii()
    assert len(texto.encode("utf-8")) == tamanho
    assert texto.endswith(f"[FIM {tamanho}]")


def test_texto_ascii_mantem_os_marcadores():
    texto = gerar_texto_teste(1000, AGORA, ascii_puro=True)
    assert texto[500 - len("[0500]") : 500] == "[0500]"


def test_cli_aceita_sem_acentos(capsys):
    with pytest.raises(SystemExit):
        main(["enviar-teste", "--help"])
    assert "--sem-acentos" in capsys.readouterr().out
