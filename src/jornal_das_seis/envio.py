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
from jornal_das_seis.resumidores.gemini import RedatorSemanalGemini, ResumidorGemini
from jornal_das_seis.semana import RedatorIndisponivel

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
    """Grava cada recusa num arquivo LOCAL: o corpo da resposta e o texto
    recusado, ambos redigidos (o texto pode trazer notícia das cidades).

    O corpo do CallMeBot ecoa o telefone: por isso ele vai para um arquivo
    fora do Git e nunca para o log, que é público no Actions. Uma linha por
    recusa (mais uma com o texto, se houver); o arquivo só é criado na primeira.
    """

    def gravar(canal: str, parte: str, erro: ErroDeEnvio, texto: str | None = None) -> None:
        corpo = " ".join((erro.detalhe or "").split())
        corpo = redigir_com_alvos(corpo, alvos) if corpo else "(sem corpo)"
        linha = f"{relogio():%Y-%m-%d %H:%M:%S} {canal} parte {parte} HTTP {erro.status}: {corpo}"
        if texto:  # D-036: o texto recusado mostra o que o filtro barrou
            recusado = redigir_com_alvos(" ⏎ ".join(texto.splitlines()), alvos)
            linha += f"\n    texto recusado: {recusado}"
        try:
            with caminho.open("a", encoding="utf-8") as arquivo:
                arquivo.write(linha + "\n")
        except OSError as erro_arquivo:  # o diagnóstico nunca derruba a entrega
            log.warning("diagnóstico: não foi possível gravar (%s)", type(erro_arquivo).__name__)

    return gravar


# D-037 revisada (02/12): a reserva das 06:00 de 01/12 só rodou às 03:21 de 02/12
# e enviou a edição de 02/12 cedo demais. Começar mais de 30 min ANTES do horário
# agendado (de hoje) só acontece com uma execução atrasada do dia anterior.
ANTECEDENCIA_MAXIMA = 30


def minutos_de_atraso(agendado_para: str, agora: datetime) -> int:
    """Minutos entre o horário agendado de hoje (Brasília) e o início; negativo = antes."""
    local = agora.astimezone(FUSO)
    hora, minuto = (int(x) for x in agendado_para.split(":"))
    agendado = local.replace(hour=hora, minute=minuto, second=0, microsecond=0)
    return int((local - agendado).total_seconds() // 60)


def atraso_de_inicio(agendado_para: str, agora: datetime) -> str:
    """Medição do cron (D-037): quanto o Actions atrasou em relação ao agendado.

    Conta a partir do início do Python, então inclui a preparação do job (~1 min).
    """
    minutos = minutos_de_atraso(agendado_para, agora)
    local = agora.astimezone(FUSO)
    return f"atraso de início: {minutos} min (agendado {agendado_para}, início {local:%H:%M})"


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
    uma_por_dia: bool = False,
    publico: bool = False,
    agendado_para: str | None = None,
    relogio: Callable[[], datetime] = lambda: datetime.now(UTC),
) -> int:
    """`uma_por_dia`, `publico` e `agendado_para` são do workflow agendado (D-037)."""
    config = Config()
    intervalos = {"whatsapp": float(intervalo_whatsapp)} if intervalo_whatsapp else {}
    fontes = carregar_todas_fontes(arquivo_fontes)
    # Redator: segredos do .env + nomes e endereços das cidades (D-019)
    configurar_logs(config.segredos() + textos_privados(fontes))
    inicio = time.monotonic()
    agora = relogio()
    hoje = agora.astimezone(FUSO).date()
    if agendado_para:
        log.info(atraso_de_inicio(agendado_para, agora))
        if minutos_de_atraso(agendado_para, agora) < -ANTECEDENCIA_MAXIMA:
            log.info(
                "execução atrasada do dia anterior (agendada para %s); nada a fazer",
                agendado_para,
            )
            return 0
    if uma_por_dia and Estado.carregar(caminho_estado).ja_saiu_hoje(hoje):
        # Execução de reserva depois de uma entrega bem-sucedida: nada a fazer.
        log.info("edição de hoje já entregue (%s); nada a fazer", f"{hoje:%d/%m/%Y}")
        return 0

    with httpx.Client() as cliente:
        coleta = coletar_todas(fontes, cliente, agora, token_futebol=config.football_data_token)
        if coleta.falhas:
            # O texto da edição traz o nome real (é só do dono); o log, que é
            # público no Actions, só o rótulo das fontes privadas ("cidade 1").
            rotulos = {f.nome: f.rotulo_publico for f in fontes} if publico else {}
            nomes_falhas = [rotulos.get(f.fonte, f.fonte) for f in coleta.falhas]
            log.warning("fontes com falha: %s", ", ".join(nomes_falhas))
        if config.gemini_api_key:
            resumidor = ResumidorGemini(config.gemini_api_key, cliente)
        else:
            resumidor = ResumidorSemResumo()
        redator = (
            RedatorSemanalGemini(config.gemini_api_key, cliente)
            if config.gemini_api_key
            else RedatorIndisponivel()
        )  # D-046: só é usado aos domingos
        edicao = gerar_edicao(
            coleta,
            Estado.carregar(caminho_estado),
            resumidor,
            hoje,
            limite,
            redator_semana=redator,
        )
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
                mensagens = _mensagens(edicao.blocos, canal)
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

    if resultado.na_fila:
        log.warning(
            "whatsapp: %d partes na fila do CallMeBot (limite de 16 a cada 240 min);"
            " podem chegar agrupadas e com atraso",
            resultado.na_fila,
        )
    for tentativa in resultado.tentativas:
        if not tentativa.ok:
            log.warning("reserva acionada: %s", tentativa.descricao())
    if resultado.parcial:
        log.warning(
            "só o %s chegou, sem as partes recusadas (%d mensagens); itens registrados",
            resultado.canal,
            resultado.partes,
        )
    else:
        log.info("%s: edição em %d mensagens", resultado.canal, resultado.partes)
    log.info(
        "entregue às %s (Brasília); %.0f s no total",
        f"{relogio().astimezone(FUSO):%H:%M}",
        time.monotonic() - inicio,
    )
    return 0
