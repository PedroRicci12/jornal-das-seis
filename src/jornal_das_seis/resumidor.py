"""Interface de resumo e a implementação de reserva (sem LLM)."""

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from jornal_das_seis.modelos import Item, Resumo


@runtime_checkable
class Resumidor(Protocol):
    def resumir(self, itens: Sequence[Item]) -> list[Resumo]:
        """Devolve um Resumo por item, na mesma ordem."""
        ...


class ResumidorSemResumo:
    """Usa o próprio trecho da fonte. É o modo de quando a cota do LLM acaba."""

    def resumir(self, itens: Sequence[Item]) -> list[Resumo]:
        return [Resumo(item_id=item.id, texto=item.trecho, com_resumo=False) for item in itens]
