"""Comando `enviar` no workflow agendado (Etapa 8, D-037).

- --uma-por-dia: a execução de reserva (05:45) não envia de novo.
- --publico: falhas de fontes privadas aparecem no log só como "cidade N".
- --agendado-para: registra o atraso de início do cron (medição de 14 dias).
Sem rede: coleta, edição e entrega são trocadas por falsos.
"""

from datetime import UTC, date, datetime

import pytest

from jornal_das_seis import envio
from jornal_das_seis.coletores.base import Falha, ResultadoColeta
from jornal_das_seis.estado import Estado

# 05:31 em Brasília = 08:31 UTC
AGORA = datetime(2026, 11, 19, 8, 31, tzinfo=UTC)
HOJE = date(2026, 11, 19)


class Parou(Exception):
    """Sinal de que o fluxo chegou ao ponto vigiado."""


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # sem .env real: nenhum segredo de verdade entra no teste
    (tmp_path / "fontes.toml").write_text("", encoding="utf-8")
    return tmp_path


def _estado(pasta, ultima):
    caminho = pasta / "enviados.json"
    estado = Estado()
    estado.ultima_edicao = ultima
    estado.salvar(caminho)
    return caminho


def _vigiar_coleta(monkeypatch):
    def coleta(*args, **kwargs):
        raise Parou

    monkeypatch.setattr(envio, "coletar_todas", coleta)


def test_uma_por_dia_nao_coleta_nem_envia_se_a_edicao_de_hoje_ja_saiu(pasta, monkeypatch, capsys):
    _vigiar_coleta(monkeypatch)
    caminho = _estado(pasta, HOJE)

    codigo = envio.enviar(
        pasta / "fontes.toml", caminho, confirmar=True, uma_por_dia=True, relogio=lambda: AGORA
    )
    assert codigo == 0
    assert "edição de hoje já entregue" in capsys.readouterr().err


def test_uma_por_dia_segue_normalmente_se_a_ultima_edicao_foi_ontem(pasta, monkeypatch):
    _vigiar_coleta(monkeypatch)
    caminho = _estado(pasta, date(2026, 11, 18))
    with pytest.raises(Parou):
        envio.enviar(
            pasta / "fontes.toml", caminho, confirmar=True, uma_por_dia=True, relogio=lambda: AGORA
        )


def test_sem_uma_por_dia_envia_mesmo_com_edicao_de_hoje(pasta, monkeypatch):
    _vigiar_coleta(monkeypatch)
    caminho = _estado(pasta, HOJE)
    with pytest.raises(Parou):
        envio.enviar(pasta / "fontes.toml", caminho, confirmar=True, relogio=lambda: AGORA)


def test_dia_e_o_de_brasilia_nao_o_de_utc(pasta, monkeypatch, capsys):
    """01:30 UTC de 19/11 ainda é 18/11 em Brasília."""
    _vigiar_coleta(monkeypatch)
    caminho = _estado(pasta, date(2026, 11, 18))
    madrugada = datetime(2026, 11, 19, 1, 30, tzinfo=UTC)
    assert (
        envio.enviar(pasta / "fontes.toml", caminho, uma_por_dia=True, relogio=lambda: madrugada)
        == 0
    )
    assert "edição de hoje já entregue" in capsys.readouterr().err


def test_atraso_de_inicio_e_registrado(pasta, monkeypatch, capsys):
    _vigiar_coleta(monkeypatch)
    with pytest.raises(Parou):
        envio.enviar(
            pasta / "fontes.toml",
            pasta / "enviados.json",
            agendado_para="05:15",
            relogio=lambda: AGORA,
        )
    assert "atraso de início: 16 min (agendado 05:15, início 05:31)" in capsys.readouterr().err


def test_falha_de_fonte_privada_aparece_no_log_so_pelo_rotulo(pasta, monkeypatch, capsys):
    privado = pasta / "cidades.local.toml"
    privado.write_text(
        '[[fonte]]\nsecao = "cidades"\nnome = "Prefeitura de Vila Inventada"\n'
        'tipo = "rss"\nurl = "https://vilainventada.example/rss"\n'
        'modo = "titulo"\nidioma = "pt"\ncidade = "Vila Inventada"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("JORNAL_FONTES_PRIVADAS", str(privado))
    coleta = ResultadoColeta()
    coleta.falhas.append(Falha("Prefeitura de Vila Inventada", "HTTP 500"))
    monkeypatch.setattr(envio, "coletar_todas", lambda *a, **k: coleta)

    def edicao(*args, **kwargs):
        raise Parou

    monkeypatch.setattr(envio, "gerar_edicao", edicao)
    with pytest.raises(Parou):
        envio.enviar(
            pasta / "fontes.toml", pasta / "enviados.json", publico=True, relogio=lambda: AGORA
        )
    saida = capsys.readouterr().err
    assert "fontes com falha: cidade 1" in saida
    assert "Vila Inventada" not in saida and "vilainventada" not in saida
