"""Interface de resumo e a implementação de reserva (sem LLM)."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from jornal_das_seis.modelos import Item, Resumo

LIMITE_DIRETO = 150  # o mesmo do resumo (D-027)


def trecho_direto(item: Item) -> str | None:
    """D-048: subtítulo curto em português já serve de resumo, sem LLM.

    Trecho em inglês precisa de tradução, e o que termina em reticências foi
    cortado pela fonte: os dois seguem para o resumidor.
    """
    trecho = item.trecho.strip()
    if item.modo != "resumo" or item.idioma != "pt":
        return None
    if not trecho or len(trecho) > LIMITE_DIRETO or trecho.endswith(("…", "...")):
        return None
    return trecho


def sem_llm(item: Item) -> Resumo:
    direto = trecho_direto(item)
    return Resumo(
        item_id=item.id, texto=direto or item.trecho, com_resumo=False, direto=direto is not None
    )


@runtime_checkable
class Resumidor(Protocol):
    def resumir(self, itens: Sequence[Item]) -> list[Resumo]:
        """Devolve um Resumo por item, na mesma ordem."""
        ...


class ResumidorSemResumo:
    """Usa o próprio trecho da fonte. É o modo de quando a cota do LLM acaba."""

    def resumir(self, itens: Sequence[Item]) -> list[Resumo]:
        return [sem_llm(item) for item in itens]
