"""D-050: em feed que mistura editorias, o link diz a seção certa.

Em 28/12, "Trump anuncia ataque militar contra Cuba" (infomoney.com.br/mundo/…)
saiu em Economia, porque o feed inteiro do InfoMoney era tratado como Economia.
Só vale para sites conferidos: em outros, "/mundo/" pode querer dizer outra coisa.
"""

from urllib.parse import urlsplit

from jornal_das_seis.modelos import Item, Secao

# None: a editoria não tem lugar no jornal e a notícia sai.
EDITORIAS: dict[str, dict[str, Secao | None]] = {
    "infomoney.com.br": {
        "mundo": Secao.MUNDO,
        "politica": Secao.BRASIL,
        "brasil": None,  # clima e cotidiano; a seção Brasil é governo federal e Congresso
    },
    "agenciabrasil.ebc.com.br": {
        "internacional": Secao.MUNDO,
        "politica": Secao.BRASIL,
        "justica": Secao.JUSTICA,
        "economia": Secao.ECONOMIA,
        "cultura": Secao.CULTURA,
    },
}


def corrigir_secoes(itens: list[Item]) -> list[Item]:
    """Editoria desconhecida fica na seção do feed. O modo nunca muda (D-010)."""
    resultado: list[Item] = []
    for item in itens:
        partes = urlsplit(str(item.link))
        site = EDITORIAS.get((partes.hostname or "").removeprefix("www."), {})
        secao = site.get(partes.path.strip("/").split("/")[0], item.secao)
        if secao is not None:
            resultado.append(
                item if secao == item.secao else item.model_copy(update={"secao": secao})
            )
    return resultado
