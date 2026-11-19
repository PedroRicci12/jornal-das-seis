"""Interface comum dos canais de envio."""

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

# Timeout padrão (segundos) das requisições de envio.
TIMEOUT_ENVIO = 30.0


@dataclass(frozen=True)
class ResultadoEnvio:
    canal: str
    # Início do corpo da resposta, quando o canal o guarda. Pode conter dado
    # pessoal: nunca registrar sem passar por redigir_com_alvos().
    detalhe: str | None = None
    # D-038: aceita, mas na fila do serviço (CallMeBot HTTP 210); chega depois.
    na_fila: bool = False


class ErroDeEnvio(Exception):
    """Falha ao enviar. A mensagem nunca contém URL, chave, token ou telefone.

    `detalhe` guarda o início do corpo da resposta, para diagnóstico (ex.: o
    403 do CallMeBot). Ele NÃO entra em str(erro) e só pode ser mostrado
    depois de redigido (redigir_com_alvos).
    """

    def __init__(
        self, mensagem: str, detalhe: str | None = None, status: int | None = None
    ) -> None:
        super().__init__(mensagem)
        self.detalhe = detalhe
        self.status = status  # código HTTP, quando houver (a entrega decide se reenvia)


@runtime_checkable
class Canal(Protocol):
    nome: str
    limite_caracteres: int | None  # None = uma mensagem só, sem limite

    def enviar(self, texto: str) -> ResultadoEnvio:
        """Envia o texto ou levanta ErroDeEnvio."""
        ...
