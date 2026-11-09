"""Logging que nunca imprime segredos.

O GitHub mascara nos logs o valor exato de cada secret, mas não as formas
codificadas: "+55..." vira "%2B55..." numa query string e escapa da máscara.
O Redator cobre o valor cru e as formas URL-encoded.
"""

import logging
import sys
from collections.abc import Iterable
from typing import TextIO
from urllib.parse import quote, quote_plus

MASCARA = "***"
FORMATO = "%(asctime)s %(levelname)s %(name)s: %(message)s"


def variantes_url(segredo: str) -> set[str]:
    """O valor cru e as formas como ele aparece dentro de uma URL."""
    return {segredo, quote(segredo, safe=""), quote_plus(segredo)}


class Redator(logging.Filter):
    def __init__(self, segredos: Iterable[str]) -> None:
        super().__init__()
        variantes = set()
        for segredo in segredos:
            if segredo:
                variantes |= variantes_url(segredo)
        # Mais longas primeiro, para uma variante não "quebrar" outra pela metade.
        self._variantes = sorted(variantes, key=len, reverse=True)

    def redigir(self, texto: str) -> str:
        for variante in self._variantes:
            texto = texto.replace(variante, MASCARA)
        return texto

    def filter(self, record: logging.LogRecord) -> bool:
        # Formata a mensagem agora (com os args) e redige o resultado.
        record.msg = self.redigir(record.getMessage())
        record.args = None
        if record.exc_info:
            # Converte o traceback em texto já redigido e descarta o original.
            texto = logging.Formatter().formatException(record.exc_info)
            record.exc_text = self.redigir(texto)
            record.exc_info = None
        return True


def configurar_logs(
    segredos: Iterable[str], nivel: int = logging.INFO, stream: TextIO | None = None
) -> None:
    handler = logging.StreamHandler(stream or sys.stderr)
    handler.setFormatter(logging.Formatter(FORMATO))
    # O filtro fica no handler, não no logger: filtros de logger não se aplicam
    # a registros que chegam propagados de loggers filhos (ex.: "httpx").
    handler.addFilter(Redator(segredos))

    raiz = logging.getLogger()
    raiz.handlers = [handler]
    raiz.setLevel(nivel)

    # httpx registra a URL completa de cada requisição em INFO.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
