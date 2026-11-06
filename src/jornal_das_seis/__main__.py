"""Linha de comando: python -m jornal_das_seis <comando>."""

import argparse
import logging
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from jornal_das_seis.canais.base import Canal, ErroDeEnvio
from jornal_das_seis.canais.callmebot import CanalCallMeBot
from jornal_das_seis.canais.console import CanalConsole
from jornal_das_seis.canais.telegram import CanalTelegram
from jornal_das_seis.config import Config
from jornal_das_seis.log import configurar_logs

FUSO = ZoneInfo("America/Sao_Paulo")
log = logging.getLogger("jornal_das_seis")


def _criar_canal(nome: str, config: Config, cliente: httpx.Client) -> Canal:
    if nome == "console":
        return CanalConsole()
    if nome == "whatsapp":
        if not (config.callmebot_phone and config.callmebot_apikey):
            raise SystemExit("Faltam CALLMEBOT_PHONE e/ou CALLMEBOT_APIKEY no .env.")
        return CanalCallMeBot(config.callmebot_phone, config.callmebot_apikey, cliente)
    if nome == "telegram":
        if not (config.telegram_bot_token and config.telegram_chat_id):
            raise SystemExit("Faltam TELEGRAM_BOT_TOKEN e/ou TELEGRAM_CHAT_ID no .env.")
        return CanalTelegram(config.telegram_bot_token, config.telegram_chat_id, cliente)
    raise SystemExit(f"Canal desconhecido: {nome}")


def enviar_teste(nome_canal: str) -> int:
    config = Config()
    configurar_logs(config.segredos())
    agora = datetime.now(FUSO).strftime("%d/%m/%Y %H:%M")
    texto = f"Jornal das Seis: mensagem de teste ({agora}, horário de Brasília)."

    with httpx.Client() as cliente:
        canal = _criar_canal(nome_canal, config, cliente)
        try:
            canal.enviar(texto)
        except ErroDeEnvio as erro:
            log.error("envio falhou: %s", erro)
            return 1
    log.info("canal %s aceitou a mensagem (confira se ela chegou)", canal.nome)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jornal_das_seis")
    sub = parser.add_subparsers(dest="comando", required=True)
    teste = sub.add_parser("enviar-teste", help="envia uma mensagem curta de teste")
    teste.add_argument("--canal", choices=["console", "whatsapp", "telegram"], default="console")

    args = parser.parse_args(argv)
    if args.comando == "enviar-teste":
        return enviar_teste(args.canal)
    return 2


if __name__ == "__main__":
    sys.exit(main())
