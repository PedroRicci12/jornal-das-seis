"""Entrega com reserva automática: WhatsApp → Telegram → e-mail (D-029 a D-032, D-036).

- Cada canal redivide a MESMA edição (blocos) no próprio limite: 640 no
  WhatsApp, 4.096 no Telegram, uma mensagem só no e-mail.
- D-036: HTTP 403 no WhatsApp quer dizer conteúdo barrado pelo filtro do
  CallMeBot (sondas de 18/11). Reenviar o mesmo texto não adianta: a parte é
  PULADA, as seguintes seguem, e a edição inteira vai pelo próximo canal com
  um aviso dizendo qual parte faltou.
- Qualquer outra falha (rede, outro status) interrompe o canal e a edição
  INTEIRA vai pelo próximo, com aviso (D-029). O Telegram tenta mais uma vez
  em erro de rede antes de desistir.
- Intervalo entre mensagens: 30 s no WhatsApp (ajustável por `intervalos`) e
  1 s no Telegram (D-031). `esperar` é injetável para os testes não dormirem.
- Se nada chegar: ErroEntrega. O estado NÃO é gravado (isso é do chamador).
- Motivos guardados só como texto de ErroDeEnvio, que nunca contém URL,
  telefone, chave ou e-mail.
"""

import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from jornal_das_seis.canais.base import Canal, ErroDeEnvio, ResultadoEnvio
from jornal_das_seis.edicao import Edicao
from jornal_das_seis.estado import Estado
from jornal_das_seis.montagem import Bloco, dividir_mensagens, para_html

log = logging.getLogger("jornal_das_seis.entrega")

# D-031 revisada em 12/11. Com a causa do 403 achada (D-036), o intervalo não é
# mais a defesa contra bloqueio; ficou 30 s por prudência.
INTERVALOS = {"whatsapp": 30.0, "telegram": 1.0}
# D-036: canais em que um status de "conteúdo barrado" pula só aquela parte.
PULAR_RECUSADAS = {"whatsapp"}
STATUS_CONTEUDO = {403}
# Erro de rede (sem status HTTP): (espera, novas tentativas). Em 18/11 o
# Telegram deu ReadError numa parte e a edição foi parar no e-mail.
REENVIO_REDE = {"telegram": (5.0, 1)}
NOMES = {"whatsapp": "WhatsApp", "telegram": "Telegram", "email": "E-mail"}
QUEBRA = chr(10)

# (canal, parte "5/6", erro, texto recusado) -> chamado a cada recusa, para o
# diagnóstico local. O texto pode ter notícia das cidades: nunca vai para log.
AoRecusar = Callable[[str, str, ErroDeEnvio, str], None]


def _lista(numeros: Sequence[int]) -> str:
    if len(numeros) == 1:
        return str(numeros[0])
    return ", ".join(map(str, numeros[:-1])) + f" e {numeros[-1]}"


@dataclass(frozen=True)
class Tentativa:
    canal: str
    ok: bool
    partes_enviadas: int = 0
    total_partes: int = 0
    motivo: str | None = None
    parte_falha: int | None = None  # parte que interrompeu o canal
    recusadas: tuple[int, ...] = ()  # partes puladas por conteúdo barrado (D-036)
    na_fila: tuple[int, ...] = ()  # D-038: aceitas na fila (HTTP 210), podem atrasar

    def descricao(self) -> str:
        nome = NOMES.get(self.canal, self.canal)
        if self.motivo == "não configurado":
            return f"{nome} não configurado"
        textos = []
        if self.recusadas:
            if len(self.recusadas) == 1:
                partes = f"a parte {self.recusadas[0]}/{self.total_partes}"
            else:
                partes = f"as partes {_lista(self.recusadas)} de {self.total_partes}"
            textos.append(f"{nome} recusou {partes} ({self.motivo_recusa})")
        if self.na_fila:
            if len(self.na_fila) == 1:
                fila = f"a parte {self.na_fila[0]}/{self.total_partes} ficou"
                atraso = "pode chegar atrasada"
            else:
                fila = f"as partes {_lista(self.na_fila)} de {self.total_partes} ficaram"
                atraso = "podem chegar atrasadas"
            textos.append(f"{nome}: {fila} na fila do CallMeBot (HTTP 210) e {atraso}")
        if self.parte_falha is not None:
            textos.append(
                f"{nome} falhou na parte {self.parte_falha}/{self.total_partes} ({self.motivo})"
            )
        return "; ".join(textos)

    @property
    def motivo_recusa(self) -> str:
        return f"{self.canal}: HTTP {sorted(STATUS_CONTEUDO)[0]}"


@dataclass
class ResultadoEntrega:
    canal: str
    partes: int
    tentativas: list[Tentativa] = field(default_factory=list)
    # D-036: só o WhatsApp chegou, sem as partes recusadas (as reservas falharam)
    parcial: bool = False
    # D-038: partes aceitas na fila do CallMeBot (HTTP 210); chegam agrupadas depois
    na_fila: int = 0


class ErroEntrega(Exception):
    def __init__(self, tentativas: list[Tentativa]) -> None:
        super().__init__("; ".join(t.descricao() for t in tentativas))
        self.tentativas = tentativas


def _mensagens(blocos: list[Bloco], canal: Canal) -> list[str]:
    if canal.limite_caracteres is None:
        # E-mail: uma mensagem só; o bloco que abriria mensagem nova ganha um divisor.
        mensagens = [
            (QUEBRA * 2).join(
                ("———" + QUEBRA * 2 if b.nova_mensagem else "") + b.texto for b in blocos
            )
        ]
    else:
        mensagens = dividir_mensagens(blocos, canal.limite_caracteres)
    if canal.nome == "telegram":
        mensagens = [para_html(m) for m in mensagens]
    return mensagens


def _enviar_com_reenvio(
    canal: Canal,
    mensagem: str,
    esperar: Callable[[float], None],
    parte: str,
    ao_recusar: AoRecusar | None = None,
) -> ResultadoEnvio:
    """Envia uma parte. Só erro de REDE (sem status HTTP) é reenviado, e só nos
    canais de REENVIO_REDE. O log traz só canal, parte e contagens."""
    espera, reenvios = REENVIO_REDE.get(canal.nome, (0.0, 0))
    for tentativa in range(reenvios + 1):
        try:
            return canal.enviar(mensagem)
        except ErroDeEnvio as erro:
            if ao_recusar is not None:
                ao_recusar(canal.nome, parte, erro, mensagem)
            if erro.status is not None or tentativa == reenvios:
                raise
            log.warning(
                "%s: falha de rede na parte %s; nova tentativa %d/%d em %.0f s",
                canal.nome,
                parte,
                tentativa + 1,
                reenvios,
                espera,
            )
            esperar(espera)


def entregar(
    blocos: list[Bloco],
    canais: Sequence[Canal | None],
    nomes: Sequence[str] | None = None,
    esperar: Callable[[float], None] = time.sleep,
    intervalos: Mapping[str, float] | None = None,
    ao_recusar: AoRecusar | None = None,
) -> ResultadoEntrega:
    """Tenta cada canal na ordem; `None` = canal não configurado (nome em `nomes`).

    `intervalos` sobrepõe INTERVALOS só para os canais informados. `ao_recusar`
    recebe cada recusa (com o corpo em `erro.detalhe`, ainda NÃO redigido, e o
    texto recusado).
    """
    intervalo_por_canal = {**INTERVALOS, **(intervalos or {})}
    tentativas: list[Tentativa] = []
    parcial: ResultadoEntrega | None = None
    fila_total = 0  # D-038: partes do WhatsApp aceitas na fila (HTTP 210)
    for posicao, canal in enumerate(canais):
        if canal is None:
            nome = nomes[posicao] if nomes else f"canal {posicao + 1}"
            tentativas.append(Tentativa(nome, ok=False, motivo="não configurado"))
            continue

        aviso = []
        if tentativas:
            falhas = "; ".join(t.descricao() for t in tentativas)
            aviso = [Bloco(f"⚠️ {falhas}. Edição completa abaixo.")]
        mensagens = _mensagens(aviso + list(blocos), canal)
        total = len(mensagens)

        enviadas = 0
        na_fila: list[int] = []
        recusadas: list[int] = []
        falha: tuple[int, str] | None = None
        for numero, mensagem in enumerate(mensagens, start=1):
            if numero > 1:
                esperar(intervalo_por_canal.get(canal.nome, 1.0))
            parte = f"{numero}/{total}"
            try:
                envio = _enviar_com_reenvio(canal, mensagem, esperar, parte, ao_recusar)
            except ErroDeEnvio as erro:
                if canal.nome in PULAR_RECUSADAS and erro.status in STATUS_CONTEUDO:
                    recusadas.append(numero)
                    log.warning(
                        "%s: HTTP %s na parte %s; parte pulada (conteúdo barrado)",
                        canal.nome,
                        erro.status,
                        parte,
                    )
                    continue
                falha = (numero, str(erro))
                break
            enviadas += 1
            if envio is not None and envio.na_fila:
                na_fila.append(numero)
                log.info("%s: parte %s aceita (na fila do CallMeBot, HTTP 210)", canal.nome, parte)
            else:
                log.info("%s: parte %s aceita", canal.nome, parte)

        fila_total += len(na_fila)
        # D-038: com parte na fila (pode chegar só no próximo envio, como nas
        # sondas de 18/11), o próximo canal também recebe a edição completa.
        if falha is None and not recusadas and not na_fila:
            tentativas.append(Tentativa(canal.nome, True, enviadas, total))
            return ResultadoEntrega(
                canal=canal.nome, partes=enviadas, tentativas=tentativas, na_fila=fila_total
            )

        tentativas.append(
            Tentativa(
                canal.nome,
                False,
                enviadas,
                total,
                motivo=falha[1] if falha else None,
                parte_falha=falha[0] if falha else None,
                recusadas=tuple(recusadas),
                na_fila=tuple(na_fila),
            )
        )
        if enviadas and parcial is None:
            parcial = ResultadoEntrega(
                canal=canal.nome, partes=enviadas, parcial=True, na_fila=len(na_fila)
            )

    if parcial is not None:  # nenhuma reserva chegou, mas parte da edição sim
        parcial.tentativas = tentativas
        return parcial
    raise ErroEntrega(tentativas)


def entregar_e_registrar(
    edicao: Edicao,
    canais: Sequence[Canal | None],
    caminho_estado: Path,
    hoje: date,
    nomes: Sequence[str] | None = None,
    esperar: Callable[[float], None] = time.sleep,
    intervalos: Mapping[str, float] | None = None,
    ao_recusar: AoRecusar | None = None,
) -> ResultadoEntrega:
    """Entrega e registra no estado todos os itens da edição (com poda de 30 dias).

    D-036: mesmo quando só o WhatsApp chegou, com partes puladas, tudo é
    registrado: o texto barrado seria barrado de novo amanhã. Com ErroEntrega,
    o estado não muda e as notícias voltam amanhã (D-021)."""
    resultado = entregar(
        edicao.blocos,
        canais,
        nomes=nomes,
        esperar=esperar,
        intervalos=intervalos,
        ao_recusar=ao_recusar,
    )
    estado = Estado.carregar(caminho_estado)
    estado.registrar(edicao.itens, hoje)
    estado.registrar_semana(edicao.itens, hoje, edicao.resumos)  # D-046: só seções públicas
    estado.ultima_edicao = hoje  # D-037: a execução de reserva não envia de novo
    estado.podar(hoje)
    estado.salvar(caminho_estado)
    return resultado
