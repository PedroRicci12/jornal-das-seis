"""Regras do workflow agendado (D-037), conferidas lendo o YAML."""

import re
from pathlib import Path

import pytest
import yaml

ARQUIVO = Path(__file__).parent.parent / ".github" / "workflows" / "edicao.yml"


@pytest.fixture(scope="module")
def workflow():
    return yaml.safe_load(ARQUIVO.read_text(encoding="utf-8"))


def _gatilhos(workflow):
    # O YAML 1.1 lê a chave `on` como o booleano True.
    return workflow.get("on", workflow.get(True))


def _passos(workflow):
    [job] = workflow["jobs"].values()
    return job["steps"]


def test_dois_horarios_em_brasilia_e_disparo_manual(workflow):
    gatilhos = _gatilhos(workflow)
    assert gatilhos["schedule"] == [
        {"cron": "15 5 * * *", "timezone": "America/Sao_Paulo"},
        {"cron": "45 5 * * *", "timezone": "America/Sao_Paulo"},
    ]
    assert "workflow_dispatch" in gatilhos


def test_uma_execucao_por_vez_sem_cancelar_a_outra(workflow):
    assert workflow["concurrency"] == {"group": "edicao", "cancel-in-progress": False}


def test_permissao_minima(workflow):
    assert workflow["permissions"] == {"contents": "write"}


def test_actions_pinadas_por_sha_e_sem_credenciais_persistidas(workflow):
    for passo in _passos(workflow):
        if "uses" not in passo:
            continue
        assert re.fullmatch(r"[\w.-]+/[\w.-]+@[0-9a-f]{40}", passo["uses"]), passo["uses"]
        if passo["uses"].startswith("actions/checkout@"):
            assert passo["with"]["persist-credentials"] is False


def test_segredos_so_no_env_dos_passos_que_precisam(workflow):
    texto = ARQUIVO.read_text(encoding="utf-8")
    for passo in _passos(workflow):
        fora_do_env = {k: v for k, v in passo.items() if k != "env"}
        assert "secrets." not in str(fora_do_env), passo.get("name")
    usados = set(re.findall(r"secrets\.(\w+)", texto))
    assert usados == {
        "CALLMEBOT_PHONE",
        "CALLMEBOT_APIKEY",
        "TELEGRAM_BOT_TOKEN",
        "TELEGRAM_CHAT_ID",
        "FOOTBALL_DATA_TOKEN",
        "GEMINI_API_KEY",
        "EMAIL_REMETENTE",
        "EMAIL_SENHA_APP",
        "EMAIL_DESTINO",
        "FONTES_CIDADES",
    }


def test_envio_usa_as_travas_do_workflow(workflow):
    [envio] = [p for p in _passos(workflow) if "jornal_das_seis enviar" in p.get("run", "")]
    for opcao in ("--confirmar", "--uma-por-dia", "--publico"):
        assert opcao in envio["run"]
    assert "--diagnostico" not in envio["run"]  # o texto recusado não pode ir para o runner
