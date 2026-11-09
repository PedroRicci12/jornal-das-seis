"""Texto de tamanho exato para medir os limites do canal (teste do CallMeBot).

O texto imita uma edição real: tem acentos e emojis, que ocupam bem mais
espaço dentro da URL (é -> %C3%A9). Marcadores mostram onde uma mensagem foi
cortada, e o [FIM N] mostra se ela chegou inteira.
"""

from datetime import datetime
from itertools import cycle

import httpx

MINIMO = 50
INTERVALO_MARCADOR = 500

PARAGRAFO = (
    "Edição de teste do Jornal das Seis 📰 com ação, coração, café, avô e pão. "
    "Notícias públicas de economia, tecnologia e futebol ⚽ chegam às seis da manhã. "
)


def gerar_texto_teste(tamanho: int, agora: datetime) -> str:
    """Devolve exatamente `tamanho` caracteres (pontos de código Unicode)."""
    if tamanho < MINIMO:
        raise ValueError(f"tamanho mínimo é {MINIMO}")

    texto = f"Teste {tamanho} caracteres ({agora:%d/%m %H:%M}). "
    fim = f" [FIM {tamanho}]"
    limite = tamanho - len(fim)
    fonte = cycle(PARAGRAFO)
    proximo = INTERVALO_MARCADOR

    while len(texto) < limite:
        marcador = f"[{proximo:04d}]"
        # O marcador [0500] termina exatamente no caractere 500.
        if proximo <= limite and len(texto) + len(marcador) == proximo:
            texto += marcador
            proximo += INTERVALO_MARCADOR
        else:
            texto += next(fonte)
    return texto + fim


def tamanho_na_url(texto: str) -> int:
    """Quantos caracteres o texto ocupa na query string, codificado como o
    httpx codifica. Mede só o texto: não depende de telefone nem de chave."""
    return len(str(httpx.QueryParams({"text": texto}))) - len("text=")
