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


class ErroDeEnvio(Exception):
    """Falha ao enviar. A mensagem nunca contém URL, chave, token ou telefone."""


@runtime_checkable
class Canal(Protocol):
    nome: str
    limite_caracteres: int | None  # None = uma mensagem só, sem limite

    def enviar(self, texto: str) -> ResultadoEnvio:
        """Envia o texto ou levanta ErroDeEnvio."""
        ...
