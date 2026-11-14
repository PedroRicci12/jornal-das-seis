"""Entrega com reserva automática: WhatsApp → Telegram → e-mail (D-029 a D-032).

- Cada canal redivide a MESMA edição (blocos) no próprio limite: 700 no
  WhatsApp, 4.096 no Telegram, uma mensagem só no e-mail.
- Falhou qualquer parte? A edição INTEIRA vai pelo próximo canal, com um
  aviso no topo dizendo o que falhou (D-029).
- Intervalo entre mensagens: 10 s no WhatsApp (provisório) e 1 s no
  Telegram (D-031). `esperar` é injetável para os testes não dormirem.
- Se todos falharem: ErroEntrega. O estado NÃO é gravado (isso é do chamador).
- Motivos guardados só como texto de ErroDeEnvio, que nunca contém URL,
  telefone, chave ou e-mail.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from jornal_das_seis.canais.base import Canal, ErroDeEnvio
from jornal_das_seis.edicao import Edicao
from jornal_das_seis.estado import Estado
from jornal_das_seis.montagem import Bloco, dividir_mensagens, para_html

# D-031 revisada em 12/11: 10 s levou HTTP 403 na 8ª mensagem da 1ª edição real.
INTERVALOS = {"whatsapp": 30.0, "telegram": 1.0}
# Decisão de 13/11: no 403 (bloqueio curto do CallMeBot), espera 2 min e
# reenvia a mesma parte até 2 vezes antes de cair na reserva.
REENVIO = {"whatsapp": (120.0, 2)}
STATUS_BLOQUEIO = {403, 429}
NOMES = {"whatsapp": "WhatsApp", "telegram": "Telegram", "email": "E-mail"}
QUEBRA = chr(10)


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


def _enviar_com_reenvio(canal: Canal, mensagem: str, esperar: Callable[[float], None]) -> None:
    """Bloqueio curto do canal (403/429) -> espera e reenvia a MESMA parte.

    Observado em 12 e 13/11: o CallMeBot recusa com 403 depois de algumas
    mensagens seguidas e volta a aceitar ~1,5 min depois. Outros erros (ou o
    bloqueio que persiste) sobem para a entrega cair no próximo canal.
    """
    espera, reenvios = REENVIO.get(canal.nome, (0.0, 0))
    for tentativa in range(reenvios + 1):
        try:
            canal.enviar(mensagem)
            return
        except ErroDeEnvio as erro:
            if erro.status not in STATUS_BLOQUEIO or tentativa == reenvios:
                raise
            esperar(espera)


def entregar(
    blocos: list[Bloco],
    canais: Sequence[Canal | None],
    nomes: Sequence[str] | None = None,
    esperar: Callable[[float], None] = time.sleep,
) -> ResultadoEntrega:
    """Tenta cada canal na ordem; `None` = canal não configurado (nome em `nomes`)."""
    tentativas: list[Tentativa] = []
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
                    esperar(INTERVALOS.get(canal.nome, 1.0))
                _enviar_com_reenvio(canal, mensagem, esperar)
                enviadas += 1
        except ErroDeEnvio as erro:
            tentativas.append(
                Tentativa(canal.nome, False, enviadas, len(mensagens), motivo=str(erro))
            )
            continue
        tentativas.append(Tentativa(canal.nome, True, enviadas, len(mensagens)))
        return ResultadoEntrega(canal=canal.nome, partes=enviadas, tentativas=tentativas)
    raise ErroEntrega(tentativas)


def entregar_e_registrar(
    edicao: Edicao,
    canais: Sequence[Canal | None],
    caminho_estado: Path,
    hoje: date,
    nomes: Sequence[str] | None = None,
    esperar: Callable[[float], None] = time.sleep,
) -> ResultadoEntrega:
    """Entrega e, SÓ SE algum canal entregou a edição inteira, registra os itens
    no estado (com poda de 30 dias). Com ErroEntrega, o estado não muda e as
    notícias voltam na próxima edição (D-021)."""
    resultado = entregar(edicao.blocos, canais, nomes=nomes, esperar=esperar)
    estado = Estado.carregar(caminho_estado)
    estado.registrar(edicao.itens, hoje)
    estado.podar(hoje)
    estado.salvar(caminho_estado)
    return resultado
