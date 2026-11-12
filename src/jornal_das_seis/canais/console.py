"""Canal que só imprime: usado para gerar a edição localmente sem enviar."""

import sys
from typing import TextIO

from jornal_das_seis.canais.base import ResultadoEnvio


class CanalConsole:
    nome = "console"
    limite_caracteres = None  # sem limite

    def __init__(self, saida: TextIO | None = None) -> None:
        self._saida = saida or sys.stdout

    def enviar(self, texto: str) -> ResultadoEnvio:
        print(texto, file=self._saida)
        return ResultadoEnvio(canal=self.nome)
