"""Configuração HTTP comum de coleta: identificação do projeto e timeout.

Toda requisição de coleta se identifica (coleta responsável) sem dado pessoal.
"""

import httpx

USER_AGENT = "JornalDasSeis/0.1 (+https://github.com/PedroRicci12/jornal-das-seis)"
TIMEOUT = 20.0


def baixar(
    cliente: httpx.Client,
    url: str,
    cabecalhos: dict[str, str] | None = None,
    **params: str | int,
) -> httpx.Response:
    """GET com o User-Agent do projeto, timeout e redirecionamentos.

    Credenciais vão em `cabecalhos`, nunca na URL: a URL aparece em logs e
    mensagens de erro do httpx; os cabeçalhos não.
    """
    return cliente.get(
        url,
        params=params or None,
        headers={"User-Agent": USER_AGENT, **(cabecalhos or {})},
        timeout=TIMEOUT,
        follow_redirects=True,
    )
