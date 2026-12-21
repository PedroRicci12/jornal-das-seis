"""Linha de comando: python -m jornal_das_seis <comando>."""

import argparse
import logging
import sys
from datetime import UTC, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx

from jornal_das_seis.canais.base import Canal, ErroDeEnvio
from jornal_das_seis.canais.callmebot import CanalCallMeBot
from jornal_das_seis.canais.console import CanalConsole
from jornal_das_seis.canais.email import CanalEmail
from jornal_das_seis.canais.telegram import CanalTelegram
from jornal_das_seis.coletores.base import coletar_todas
from jornal_das_seis.config import Config
from jornal_das_seis.edicao import (
    exportar_fontes,
    formatar_edicao,
    gerar_edicao,
)
from jornal_das_seis.envio import enviar as executar_envio
from jornal_das_seis.estado import ARQUIVO_LOCAL, Estado
from jornal_das_seis.fontes import carregar_todas_fontes
from jornal_das_seis.inspecao import formatar_coleta
from jornal_das_seis.log import configurar_logs
from jornal_das_seis.modelos import Secao
from jornal_das_seis.montagem import LIMITE_MENSAGEM
from jornal_das_seis.privacidade import alvos_da_config, redigir_com_alvos
from jornal_das_seis.resumidor import ResumidorSemResumo
from jornal_das_seis.resumidores.gemini import RedatorSemanalGemini, ResumidorGemini
from jornal_das_seis.semana import RedatorIndisponivel
from jornal_das_seis.texto_teste import MINIMO, gerar_texto_teste, tamanho_na_url

FUSO = ZoneInfo("America/Sao_Paulo")
ARQUIVO_FONTES = Path("fontes/fontes.toml")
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
    if nome == "email":
        if not (config.email_remetente and config.email_senha_app and config.email_destino):
            raise SystemExit("Faltam EMAIL_REMETENTE, EMAIL_SENHA_APP e/ou EMAIL_DESTINO no .env.")
        return CanalEmail(
            config.email_remetente,
            config.email_senha_app,
            config.email_destino,
            assunto="Jornal das Seis · teste do canal de e-mail",
        )
    raise SystemExit(f"Canal desconhecido: {nome}")


def _detalhe_redigido(erro: ErroDeEnvio, config: Config) -> str:
    """Corpo da resposta de erro sem telefone, chave nem outras variantes."""
    return redigir_com_alvos(erro.detalhe or "", alvos_da_config(config))


def enviar_teste(
    nome_canal: str,
    tamanho: int | None = None,
    mostrar_resposta: bool = False,
    ascii_puro: bool = False,
) -> int:
    config = Config()
    configurar_logs(config.segredos())
    agora = datetime.now(FUSO)
    if tamanho is None:
        texto = f"Jornal das Seis: mensagem de teste ({agora:%d/%m/%Y %H:%M}, horário de Brasília)."
    else:
        texto = gerar_texto_teste(tamanho, agora, ascii_puro=ascii_puro)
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
            if mostrar_resposta and erro.detalhe:
                log.info(
                    "início da resposta de erro (redigido): %r", _detalhe_redigido(erro, config)
                )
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


def _intervalo_valido(valor: str) -> int:
    """Segundos entre as partes do WhatsApp; inteiro >= 1 (erro de uso no argparse)."""
    try:
        segundos = int(valor)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{valor}' não é um número inteiro") from None
    if segundos < 1:
        raise argparse.ArgumentTypeError("o mínimo é 1 segundo")
    return segundos


def _horario_valido(valor: str) -> str:
    """HH:MM de 00:00 a 23:59 (erro de uso no argparse)."""
    try:
        hora, minuto = (int(x) for x in valor.split(":"))
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{valor}' não está no formato HH:MM") from None
    if not (0 <= hora <= 23 and 0 <= minuto <= 59):
        raise argparse.ArgumentTypeError(f"'{valor}' não é um horário válido")
    return f"{hora:02d}:{minuto:02d}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jornal_das_seis")
    sub = parser.add_subparsers(dest="comando", required=True)
    teste = sub.add_parser("enviar-teste", help="envia uma mensagem curta de teste")
    teste.add_argument(
        "--canal", choices=["console", "whatsapp", "telegram", "email"], default="console"
    )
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
    teste.add_argument(
        "--sem-acentos",
        action="store_true",
        help="com --tamanho: texto só ASCII (1 caractere = 1 byte), para medir o limite em bytes",
    )

    coleta = sub.add_parser("coletar", help="coleta as fontes e mostra o resultado (não envia)")
    coleta.add_argument("--secao", choices=[s.value for s in Secao], help="só esta seção")
    coleta.add_argument("--fontes", type=Path, default=ARQUIVO_FONTES, help="TOML de fontes")

    ed = sub.add_parser(
        "edicao", help="monta a edição de hoje e mostra (não envia, não grava estado)"
    )
    ed.add_argument("--fontes", type=Path, default=ARQUIVO_FONTES, help="TOML de fontes")
    ed.add_argument("--estado", type=Path, default=ARQUIVO_LOCAL, help="estado a consultar")
    ed.add_argument("--limite", type=int, default=LIMITE_MENSAGEM, help="caracteres por mensagem")
    ed.add_argument("--sem-llm", action="store_true", help="não chama o Gemini (trecho da fonte)")
    ed.add_argument(
        "--com-fontes", type=Path, help="grava fonte x resumo neste arquivo (para o revisor)"
    )
    ed.add_argument(
        "--domingo", action="store_true", help="mostra o bloco da semana mesmo fora do domingo"
    )

    env = sub.add_parser(
        "enviar", help="monta e ENTREGA a edição (só com --confirmar); grava estado se der certo"
    )
    env.add_argument("--fontes", type=Path, default=ARQUIVO_FONTES, help="TOML de fontes")
    env.add_argument("--estado", type=Path, default=ARQUIVO_LOCAL, help="arquivo de estado")
    env.add_argument("--confirmar", action="store_true", help="envia de verdade")
    env.add_argument(
        "--pular-whatsapp", action="store_true", help="testa a reserva: começa pelo Telegram"
    )
    env.add_argument(
        "--intervalo-whatsapp",
        type=_intervalo_valido,
        metavar="SEGUNDOS",
        help="segundos entre as partes do WhatsApp (padrão: 30)",
    )
    env.add_argument(
        "--diagnostico",
        type=Path,
        metavar="ARQ",
        help="grava neste arquivo LOCAL o corpo (redigido) de cada recusa; fora do Git",
    )
    # D-037: opções do workflow agendado
    env.add_argument(
        "--uma-por-dia",
        action="store_true",
        help="não envia se a edição de hoje já saiu (execução de reserva)",
    )
    env.add_argument(
        "--publico",
        action="store_true",
        help="log público (Actions): fontes privadas aparecem só como 'cidade N'",
    )
    env.add_argument(
        "--agendado-para",
        type=_horario_valido,
        metavar="HH:MM",
        help="horário agendado do cron, para registrar o atraso de início",
    )

    args = parser.parse_args(argv)
    if args.comando == "enviar":
        return executar_envio(
            args.fontes,
            args.estado,
            args.confirmar,
            args.pular_whatsapp,
            intervalo_whatsapp=args.intervalo_whatsapp,
            diagnostico=args.diagnostico,
            uma_por_dia=args.uma_por_dia,
            publico=args.publico,
            agendado_para=args.agendado_para,
        )
    if args.comando == "edicao":
        return edicao(
            args.fontes, args.estado, args.limite, args.sem_llm, args.com_fontes, args.domingo
        )
    if args.comando == "enviar-teste":
        return enviar_teste(args.canal, args.tamanho, args.mostrar_resposta, args.sem_acentos)
    if args.comando == "coletar":
        return coletar(args.fontes, args.secao)
    return 2


def coletar(arquivo: Path, secao: str | None) -> int:
    configurar_logs([])
    fontes = [f for f in carregar_todas_fontes(arquivo) if secao is None or f.secao == secao]
    with httpx.Client() as cliente:
        resultado = coletar_todas(
            fontes, cliente, datetime.now(UTC), token_futebol=Config().football_data_token
        )
    sys.stdout.reconfigure(encoding="utf-8")
    print(formatar_coleta(resultado))
    return 0


def edicao(
    arquivo: Path,
    caminho_estado: Path,
    limite: int,
    sem_llm: bool = False,
    com_fontes: Path | None = None,
    domingo: bool = False,
) -> int:
    """Edição local: coleta real, resumo com o Gemini (se houver chave e não for
    --sem-llm), sem envio e sem gravar estado."""
    config = Config()
    configurar_logs(config.segredos())
    agora = datetime.now(UTC)
    with httpx.Client() as cliente:
        coleta = coletar_todas(
            carregar_todas_fontes(arquivo),
            cliente,
            agora,
            token_futebol=config.football_data_token,
        )
        if sem_llm or not config.gemini_api_key:
            resumidor = ResumidorSemResumo()
            redator = RedatorIndisponivel()
        else:
            resumidor = ResumidorGemini(config.gemini_api_key, cliente)
            redator = RedatorSemanalGemini(config.gemini_api_key, cliente)
        resultado = gerar_edicao(
            coleta,
            Estado.carregar(caminho_estado),
            resumidor,
            agora.astimezone(FUSO).date(),
            limite=limite,
            redator_semana=redator,
            domingo=True if domingo else None,
        )
    sys.stdout.reconfigure(encoding="utf-8")
    print(formatar_edicao(resultado, limite))
    metricas = getattr(resumidor, "metricas", None)
    if metricas:
        print(
            f"Resumo: {metricas.modelo} · {metricas.requisicoes} requisições · "
            f"{metricas.tokens_entrada} tokens de entrada · {metricas.tokens_saida} de saída · "
            f"{metricas.resumidos} resumidos · {metricas.sem_resumo} sem resumo"
            + (f" · motivos: {'; '.join(metricas.motivos)}" if metricas.motivos else "")
        )
    else:
        print("Resumo: sem LLM (--sem-llm ou GEMINI_API_KEY ausente)")
    if com_fontes:
        com_fontes.write_text(exportar_fontes(resultado), encoding="utf-8")
        print(f"Fonte x resumo gravado em {com_fontes}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
