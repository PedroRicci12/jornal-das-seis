"""Entrega com reserva automática: WhatsApp → Telegram → e-mail (D-029 a D-032).

- Cada canal redivide a MESMA edição (blocos) no próprio limite: 700 no
  WhatsApp, 4.096 no Telegram, uma mensagem só no e-mail.
- D-035: o WhatsApp recebe a edição COMPACTA (até 3 partes) e o Telegram
  recebe SEMPRE a completa; o e-mail, só se o Telegram falhar.
- Falhou qualquer parte? A edição INTEIRA vai pelo próximo canal, com um
  aviso no topo dizendo o que falhou (D-029).
- Intervalo entre mensagens: 30 s no WhatsApp (provisório, ajustável por
  `intervalos`) e 1 s no Telegram (D-031). `esperar` é injetável para os testes não dormirem.
- Se todos falharem: ErroEntrega. O estado NÃO é gravado (isso é do chamador).
- Motivos guardados só como texto de ErroDeEnvio, que nunca contém URL,
  telefone, chave ou e-mail.
"""

import logging
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from jornal_das_seis.canais.base import Canal, ErroDeEnvio
from jornal_das_seis.edicao import Edicao
from jornal_das_seis.estado import Estado
from jornal_das_seis.montagem import Bloco, dividir_mensagens, para_html

log = logging.getLogger("jornal_das_seis.entrega")

# D-031 revisada em 12/11: 10 s levou HTTP 403 na 8ª mensagem da 1ª edição real.
INTERVALOS = {"whatsapp": 30.0, "telegram": 1.0}
# Decisão de 13/11: no 403 (bloqueio curto do CallMeBot), espera 2 min e
# reenvia a mesma parte até 2 vezes antes de cair na reserva.
REENVIO = {"whatsapp": (120.0, 2)}
STATUS_BLOQUEIO = {403, 429}
NOMES = {"whatsapp": "WhatsApp", "telegram": "Telegram", "email": "E-mail"}
QUEBRA = chr(10)

# (canal, parte "5/6", erro) -> chamado a cada recusa, para diagnóstico (15/11)
AoRecusar = Callable[[str, str, ErroDeEnvio], None]


@dataclass(frozen=True)
class Tentativa:
    canal: str
    ok: bool
    partes_enviadas: int = 0
    total_partes: int = 0
    motivo: str | None = None

    def descricao(self) -> str:
        nome = NOMES.get(self.canal, self.canal)
        if self.motivo == "não configurado":
            return f"{nome} não configurado"
        parte = self.partes_enviadas + 1
        return f"{nome} falhou na parte {parte}/{self.total_partes} ({self.motivo})"


@dataclass
class ResultadoEntrega:
    canal: str
    partes: int
    tentativas: list[Tentativa] = field(default_factory=list)


class ErroEntrega(Exception):
    def __init__(self, tentativas: list[Tentativa]) -> None:
        super().__init__("; ".join(t.descricao() for t in tentativas))
        self.tentativas = tentativas


def _mensagens(blocos: list[Bloco], canal: Canal) -> list[str]:
    if canal.limite_caracteres is None:
        mensagens = [(QUEBRA * 2).join(b.texto for b in blocos)]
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
) -> None:
    """Bloqueio curto do canal (403/429) -> espera e reenvia a MESMA parte.

    Observado em 12 e 13/11: o CallMeBot recusa com 403 depois de algumas
    mensagens seguidas e volta a aceitar ~1,5 min depois (em 14/11, o bloqueio
    passou de 4 min). Outros erros (ou o bloqueio que persiste) sobem para a
    entrega cair no próximo canal. O log traz só canal, status e contagens.
    """
    espera, reenvios = REENVIO.get(canal.nome, (0.0, 0))
    for tentativa in range(reenvios + 1):
        try:
            canal.enviar(mensagem)
            return
        except ErroDeEnvio as erro:
            if ao_recusar is not None:
                ao_recusar(canal.nome, parte, erro)
            if erro.status not in STATUS_BLOQUEIO or tentativa == reenvios:
                raise
            log.warning(
                "%s: HTTP %s na parte %s; nova tentativa %d/%d em %.0f s",
                canal.nome,
                erro.status,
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
    falhas_anteriores: Sequence[Tentativa] = (),
) -> ResultadoEntrega:
    """Tenta cada canal na ordem; `None` = canal não configurado (nome em `nomes`).

    `intervalos` sobrepõe INTERVALOS só para os canais informados (ex.: o
    teste de 14/11 com 5 min entre as partes do WhatsApp). `ao_recusar` recebe
    cada recusa (com o corpo em `erro.detalhe`, ainda NÃO redigido).
    `falhas_anteriores` entram no aviso do primeiro canal (D-035: a falha da
    compacta no WhatsApp aparece no topo da completa no Telegram).
    """
    intervalo_por_canal = {**INTERVALOS, **(intervalos or {})}
    tentativas: list[Tentativa] = list(falhas_anteriores)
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

        enviadas = 0
        try:
            for mensagem in mensagens:
                if enviadas:
                    esperar(intervalo_por_canal.get(canal.nome, 1.0))
                parte = f"{enviadas + 1}/{len(mensagens)}"
                _enviar_com_reenvio(canal, mensagem, esperar, parte, ao_recusar)
                enviadas += 1
                log.info("%s: parte %s aceita", canal.nome, parte)
        except ErroDeEnvio as erro:
            tentativas.append(
                Tentativa(canal.nome, False, enviadas, len(mensagens), motivo=str(erro))
            )
            continue
        tentativas.append(Tentativa(canal.nome, True, enviadas, len(mensagens)))
        return ResultadoEntrega(canal=canal.nome, partes=enviadas, tentativas=tentativas)
    raise ErroEntrega(tentativas)


@dataclass
class ResultadoEdicao:
    """D-035: a compacta (WhatsApp) e a completa (Telegram ou e-mail) são duas entregas."""

    compacta: ResultadoEntrega | None
    completa: ResultadoEntrega | None
    falhas: list[Tentativa] = field(default_factory=list)


def entregar_edicao(
    edicao: Edicao,
    canais: Sequence[Canal | None],
    nomes: Sequence[str] | None = None,
    esperar: Callable[[float], None] = time.sleep,
    intervalos: Mapping[str, float] | None = None,
    ao_recusar: AoRecusar | None = None,
) -> ResultadoEdicao:
    """O 1º canal, se for o WhatsApp, recebe a compacta; os demais, em ordem de
    reserva, a completa (com aviso se o WhatsApp falhou). ErroEntrega só se nada
    chegou a lugar nenhum."""
    nomes = (
        list(nomes) if nomes else [c.nome if c else f"canal {k + 1}" for k, c in enumerate(canais)]
    )
    opcoes = {"esperar": esperar, "intervalos": intervalos, "ao_recusar": ao_recusar}
    falhas: list[Tentativa] = []
    compacta = None
    reservas, nomes_reservas = list(canais), nomes
    if nomes and nomes[0] == "whatsapp":
        reservas, nomes_reservas = list(canais[1:]), nomes[1:]
        blocos = edicao.blocos_whatsapp or edicao.blocos
        try:
            compacta = entregar(blocos, canais[:1], nomes=["whatsapp"], **opcoes)
        except ErroEntrega as erro:
            falhas.extend(erro.tentativas)

    try:
        completa = entregar(
            edicao.blocos, reservas, nomes=nomes_reservas, falhas_anteriores=falhas, **opcoes
        )
    except ErroEntrega as erro:
        if compacta is None:
            raise
        return ResultadoEdicao(compacta, None, [t for t in erro.tentativas if not t.ok])
    return ResultadoEdicao(compacta, completa, [t for t in completa.tentativas if not t.ok])


def entregar_e_registrar(
    edicao: Edicao,
    canais: Sequence[Canal | None],
    caminho_estado: Path,
    hoje: date,
    nomes: Sequence[str] | None = None,
    esperar: Callable[[float], None] = time.sleep,
    intervalos: Mapping[str, float] | None = None,
    ao_recusar: AoRecusar | None = None,
) -> ResultadoEdicao:
    """Entrega (D-035) e registra no estado o que chegou (com poda de 30 dias):
    todos os itens se a completa chegou; só os da compacta se só ela chegou.
    Com ErroEntrega, o estado não muda e as notícias voltam amanhã (D-021)."""
    resultado = entregar_edicao(
        edicao,
        canais,
        nomes=nomes,
        esperar=esperar,
        intervalos=intervalos,
        ao_recusar=ao_recusar,
    )
    if resultado.completa is not None or not edicao.blocos_whatsapp:
        registrados = edicao.itens
    else:
        registrados = edicao.itens_whatsapp
    estado = Estado.carregar(caminho_estado)
    estado.registrar(registrados, hoje)
    estado.podar(hoje)
    estado.salvar(caminho_estado)
    return resultado
