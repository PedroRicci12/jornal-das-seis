"""Opção --intervalo-whatsapp do comando `enviar` (teste do envio espaçado, 14/11)."""

import pytest

from jornal_das_seis import __main__ as cli
from jornal_das_seis.envio import estimativa_de_duracao


@pytest.mark.parametrize("valor", ["0", "-5", "abc"])
def test_intervalo_invalido_vira_erro_de_uso(valor, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["enviar", "--intervalo-whatsapp", valor])
    assert exc.value.code == 2
    assert "--intervalo-whatsapp" in capsys.readouterr().err


def test_intervalo_chega_ao_envio(monkeypatch):
    recebido = {}

    def falso(*args, **kwargs):
        recebido.update(kwargs)
        return 0

    monkeypatch.setattr(cli, "executar_envio", falso)
    assert cli.main(["enviar", "--intervalo-whatsapp", "300"]) == 0
    assert recebido["intervalo_whatsapp"] == 300


def test_sem_a_opcao_o_envio_usa_o_padrao(monkeypatch):
    recebido = {}
    monkeypatch.setattr(cli, "executar_envio", lambda *a, **k: recebido.update(k) or 0)
    cli.main(["enviar"])
    assert recebido["intervalo_whatsapp"] is None


@pytest.mark.parametrize(
    ("mensagens", "intervalo", "esperado"),
    [(9, 300, "~40 min"), (9, 30, "~4 min"), (1, 300, "~0 min"), (3, 20, "~1 min")],
)
def test_estimativa_conta_so_os_intervalos_entre_as_partes(mensagens, intervalo, esperado):
    assert estimativa_de_duracao(mensagens, intervalo) == esperado


def test_diagnostico_chega_ao_envio(monkeypatch, tmp_path):
    recebido = {}
    monkeypatch.setattr(cli, "executar_envio", lambda *a, **k: recebido.update(k) or 0)
    cli.main(["enviar", "--diagnostico", str(tmp_path / "d.txt")])
    assert recebido["diagnostico"] == tmp_path / "d.txt"
    cli.main(["enviar"])
    assert recebido["diagnostico"] is None


def test_opcoes_do_workflow_chegam_ao_envio(monkeypatch):
    recebido = {}
    monkeypatch.setattr(cli, "executar_envio", lambda *a, **k: recebido.update(k) or 0)
    cli.main(["enviar", "--uma-por-dia", "--publico", "--agendado-para", "5:15"])
    assert recebido["uma_por_dia"] and recebido["publico"]
    assert recebido["agendado_para"] == "05:15"
    cli.main(["enviar"])
    assert not recebido["uma_por_dia"] and not recebido["publico"]
    assert recebido["agendado_para"] is None


@pytest.mark.parametrize("valor", ["24:00", "5h15", "abc", "05:60"])
def test_horario_invalido_vira_erro_de_uso(valor, capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["enviar", "--agendado-para", valor])
    assert exc.value.code == 2
    assert "--agendado-para" in capsys.readouterr().err
