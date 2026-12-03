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


# --- 02/12: reserva de ontem que só rodou depois da meia-noite (revisão da D-037) ----


def test_reserva_de_ontem_atrasada_nao_envia_a_edicao_de_hoje(pasta, monkeypatch, capsys):
    # 02/12: a reserva das 06:00 de 01/12 rodou às 03:21 de 02/12 e enviou cedo demais.
    _vigiar_coleta(monkeypatch)
    madrugada = datetime(2026, 12, 2, 6, 21, tzinfo=UTC)  # 03:21 em Brasília
    codigo = envio.enviar(
        pasta / "fontes.toml",
        _estado(pasta, date(2026, 12, 1)),
        confirmar=True,
        uma_por_dia=True,
        agendado_para="06:00",
        relogio=lambda: madrugada,
    )
    assert codigo == 0
    erro = capsys.readouterr().err
    assert "execução atrasada do dia anterior (agendada para 06:00); nada a fazer" in erro


@pytest.mark.parametrize(
    ("agora_utc", "agendado"),
    [
        (datetime(2026, 12, 2, 8, 49, tzinfo=UTC), "05:50"),  # 1 min adiantado: segue
        (datetime(2026, 12, 2, 17, 0, tzinfo=UTC), "06:00"),  # reserva atrasada no mesmo dia
    ],
)
def test_adiantamento_pequeno_ou_atraso_no_mesmo_dia_seguem(
    pasta, monkeypatch, agora_utc, agendado
):
    _vigiar_coleta(monkeypatch)
    with pytest.raises(Parou):
        envio.enviar(
            pasta / "fontes.toml",
            _estado(pasta, date(2026, 12, 1)),
            confirmar=True,
            uma_por_dia=True,
            agendado_para=agendado,
            relogio=lambda: agora_utc,
        )
