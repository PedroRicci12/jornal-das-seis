"""Configuração HTTP comum de coleta: identificação do projeto e timeout.

Toda requisição de coleta se identifica (coleta responsável) sem dado pessoal.
"""

import httpx

USER_AGENT = "JornalDasSeis/0.1 (+https://github.com/PedroRicci12/jornal-das-seis)"
TIMEOUT = 20.0


def baixar(cliente: httpx.Client, url: str, **params: str | int) -> httpx.Response:
    """GET com o User-Agent do projeto, timeout e redirecionamentos."""
    return cliente.get(
        url,
        params=params or None,
        headers={"User-Agent": USER_AGENT},
        timeout=TIMEOUT,
        follow_redirects=True,
    )
