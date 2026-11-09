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
from jornal_das_seis.privacidade import alvos_da_config, redigir_com_alvos
from jornal_das_seis.texto_teste import MINIMO, gerar_texto_teste, tamanho_na_url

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


def enviar_teste(
    nome_canal: str, tamanho: int | None = None, mostrar_resposta: bool = False
) -> int:
    config = Config()
    configurar_logs(config.segredos())
    agora = datetime.now(FUSO)
    if tamanho is None:
        texto = f"Jornal das Seis: mensagem de teste ({agora:%d/%m/%Y %H:%M}, horário de Brasília)."
    else:
        texto = gerar_texto_teste(tamanho, agora)
        log.info(
            "%d caracteres visíveis; texto na URL: %d caracteres",
            len(texto),
            tamanho_na_url(texto),
        )

    with httpx.Client() as cliente:
        canal = _criar_canal(nome_canal, config, cliente)
        try:
            resultado = canal.enviar(texto)
        except ErroDeEnvio as erro:
            log.error("envio falhou: %s", erro)
            return 1
    log.info("canal %s aceitou a mensagem (confira se ela chegou)", canal.nome)

    if mostrar_resposta:
        if resultado.detalhe is None:
            log.info("o canal %s não guarda o corpo da resposta", canal.nome)
        else:
            # Redige com todas as variantes (inclusive telefone formatado)
            # antes de registrar; o Redator do log é a segunda barreira.
            corpo = redigir_com_alvos(resultado.detalhe, alvos_da_config(config))
            log.info("início da resposta (redigido): %r", corpo)
    return 0


def _tamanho_valido(valor: str) -> int:
    """Valida no argparse: erro vira mensagem de uso, não traceback."""
    try:
        tamanho = int(valor)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{valor}' não é um número inteiro") from None
    if tamanho < MINIMO:
        raise argparse.ArgumentTypeError(f"o mínimo é {MINIMO} caracteres")
    return tamanho


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jornal_das_seis")
    sub = parser.add_subparsers(dest="comando", required=True)
    teste = sub.add_parser("enviar-teste", help="envia uma mensagem curta de teste")
    teste.add_argument("--canal", choices=["console", "whatsapp", "telegram"], default="console")
    teste.add_argument(
        "--tamanho",
        type=_tamanho_valido,
        help=f"envia um texto de exatamente N caracteres (mínimo {MINIMO}), com marcadores",
    )
    teste.add_argument(
        "--mostrar-resposta",
        action="store_true",
        help="mostra o início (redigido) da resposta do canal. Rode só no seu terminal",
    )

    args = parser.parse_args(argv)
    if args.comando == "enviar-teste":
        return enviar_teste(args.canal, args.tamanho, args.mostrar_resposta)
    return 2


if __name__ == "__main__":
    sys.exit(main())
