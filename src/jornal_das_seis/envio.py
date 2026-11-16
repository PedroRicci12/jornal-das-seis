"""Comando `enviar`: coleta → edição → entrega com reserva → estado (Etapa 7).

Sem --confirmar NÃO envia: só mostra quantas mensagens cada canal receberia
(trava contra envio acidental). O log nunca traz conteúdo, URL, telefone,
chave, e-mail nem nome de cidade: só contagens, canal e motivos.
"""

import logging
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx

from jornal_das_seis.canais.base import Canal, ErroDeEnvio
from jornal_das_seis.canais.callmebot import CanalCallMeBot
from jornal_das_seis.canais.email import CanalEmail
from jornal_das_seis.canais.telegram import CanalTelegram
from jornal_das_seis.coletores.base import coletar_todas
from jornal_das_seis.config import Config
from jornal_das_seis.edicao import gerar_edicao
from jornal_das_seis.entrega import (
    INTERVALOS,
    AoRecusar,
    ErroEntrega,
    _mensagens,
    entregar_e_registrar,
)
from jornal_das_seis.estado import Estado
from jornal_das_seis.fontes import carregar_todas_fontes, textos_privados
from jornal_das_seis.log import configurar_logs
from jornal_das_seis.montagem import FUSO, LIMITE_MENSAGEM
from jornal_das_seis.privacidade import Alvos, alvos_da_config, redigir_com_alvos
from jornal_das_seis.resumidor import ResumidorSemResumo
from jornal_das_seis.resumidores.gemini import ResumidorGemini

log = logging.getLogger("jornal_das_seis.envio")


def canais_de_entrega(
    config: Config, cliente: httpx.Client, assunto: str, pular_whatsapp: bool = False
) -> tuple[list[Canal | None], list[str]]:
    """Canais na ordem de reserva; None = não configurado."""
    whatsapp = None
    if not pular_whatsapp and config.callmebot_phone and config.callmebot_apikey:
        whatsapp = CanalCallMeBot(config.callmebot_phone, config.callmebot_apikey, cliente)
    telegram = None
    if config.telegram_bot_token and config.telegram_chat_id:
        telegram = CanalTelegram(config.telegram_bot_token, config.telegram_chat_id, cliente)
    email = None
    if config.email_remetente and config.email_senha_app and config.email_destino:
        email = CanalEmail(
            config.email_remetente, config.email_senha_app, config.email_destino, assunto=assunto
        )
    canais: list[Canal | None] = [whatsapp, telegram, email]
    nomes = ["whatsapp", "telegram", "email"]
    if pular_whatsapp:  # teste manual da reserva: o WhatsApp nem entra na fila
        canais, nomes = canais[1:], nomes[1:]
    return canais, nomes


def gravador_de_diagnostico(
    caminho: Path, alvos: Alvos, relogio: Callable[[], datetime] = datetime.now
) -> AoRecusar:
    """Grava cada recusa num arquivo LOCAL, com o corpo da resposta redigido.

    O corpo do CallMeBot ecoa o telefone: por isso ele vai para um arquivo
    fora do Git e nunca para o log, que é público no Actions. Uma linha por
    recusa; o arquivo só é criado na primeira recusa.
    """

    def gravar(canal: str, parte: str, erro: ErroDeEnvio) -> None:
        corpo = " ".join((erro.detalhe or "").split())
        corpo = redigir_com_alvos(corpo, alvos) if corpo else "(sem corpo)"
        linha = f"{relogio():%Y-%m-%d %H:%M:%S} {canal} parte {parte} HTTP {erro.status}: {corpo}"
        try:
            with caminho.open("a", encoding="utf-8") as arquivo:
                arquivo.write(linha + "\n")
        except OSError as erro_arquivo:  # o diagnóstico nunca derruba a entrega
            log.warning("diagnóstico: não foi possível gravar (%s)", type(erro_arquivo).__name__)

    return gravar


def estimativa_de_duracao(mensagens: int, intervalo: float) -> str:
    """Tempo só das esperas entre as partes (sem reenvios), arredondado em minutos."""
    return f"~{round(max(mensagens - 1, 0) * intervalo / 60)} min"


def enviar(
    arquivo_fontes: Path,
    caminho_estado: Path,
    confirmar: bool = False,
    pular_whatsapp: bool = False,
    limite: int = LIMITE_MENSAGEM,
    intervalo_whatsapp: int | None = None,
    diagnostico: Path | None = None,
) -> int:
    config = Config()
    intervalos = {"whatsapp": float(intervalo_whatsapp)} if intervalo_whatsapp else {}
    fontes = carregar_todas_fontes(arquivo_fontes)
    # Redator: segredos do .env + nomes e endereços das cidades (D-019)
    configurar_logs(config.segredos() + textos_privados(fontes))
    inicio = time.monotonic()
    agora = datetime.now(UTC)
    hoje = agora.astimezone(FUSO).date()

    with httpx.Client() as cliente:
        coleta = coletar_todas(fontes, cliente, agora, token_futebol=config.football_data_token)
        if config.gemini_api_key:
            resumidor = ResumidorGemini(config.gemini_api_key, cliente)
        else:
            resumidor = ResumidorSemResumo()
        edicao = gerar_edicao(coleta, Estado.carregar(caminho_estado), resumidor, hoje, limite)
        log.info(
            "coleta: %d itens, %d indicadores, %d partidas, %d fontes com falha; edição: %d itens",
            len(coleta.itens),
            len(coleta.indicadores),
            len(coleta.partidas),
            len(coleta.falhas),
            len(edicao.itens),
        )
        canais, nomes = canais_de_entrega(
            config, cliente, f"Jornal das Seis · {hoje:%d/%m/%Y} (reserva)", pular_whatsapp
        )

        if not confirmar:
            for nome, canal in zip(nomes, canais, strict=True):
                if canal is None:
                    log.info("prévia: %s não configurado", nome)
                    continue
                compacta = nome == "whatsapp" and bool(edicao.blocos_whatsapp)
                mensagens = _mensagens(edicao.blocos_whatsapp if compacta else edicao.blocos, canal)
                if compacta:
                    log.info(
                        "prévia: whatsapp leva a compacta com %d de %d notícias",
                        len(edicao.itens_whatsapp),
                        len(edicao.itens),
                    )
                maior = max((len(m) for m in mensagens), default=0)
                intervalo = intervalos.get(nome, INTERVALOS.get(nome, 1.0))
                log.info(
                    "prévia: %s receberia %d mensagens (maior: %d; %.0f s entre elas, %s)",
                    nome,
                    len(mensagens),
                    maior,
                    intervalo,
                    estimativa_de_duracao(len(mensagens), intervalo),
                )
            log.info("NADA FOI ENVIADO. Use --confirmar para enviar de verdade.")
            return 0

        try:
            ao_recusar = None
            if diagnostico is not None:
                ao_recusar = gravador_de_diagnostico(diagnostico, alvos_da_config(config))
            resultado = entregar_e_registrar(
                edicao,
                canais,
                caminho_estado,
                hoje,
                nomes=nomes,
                intervalos=intervalos,
                ao_recusar=ao_recusar,
            )
        except ErroEntrega as erro:
            log.error("entrega falhou em todos os canais: %s", erro)
            return 1

    for tentativa in resultado.falhas:
        log.warning("reserva acionada: %s", tentativa.descricao())
    if resultado.compacta is not None:
        log.info(
            "whatsapp: compacta em %d mensagens (%d de %d notícias)",
            resultado.compacta.partes,
            len(edicao.itens_whatsapp),
            len(edicao.itens),
        )
    if resultado.completa is not None:
        log.info(
            "%s: completa em %d mensagens", resultado.completa.canal, resultado.completa.partes
        )
    else:
        log.warning("a edição completa não chegou: só os itens da compacta foram registrados")
    log.info("%.0f s no total", time.monotonic() - inicio)
    return 0
