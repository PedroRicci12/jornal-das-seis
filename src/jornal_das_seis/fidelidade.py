"""Checagens locais de fidelidade: o resumo não pode trazer o que a fonte não tem.

Heurísticas baratas e determinísticas, aplicadas a todo resumo do LLM:
- todo NÚMERO do resumo aparece no título ou no trecho (3,1 = 3.1);
- todo NOME PRÓPRIO (palavra com inicial maiúscula que não abre frase)
  aparece no título ou no trecho;
- o resumo não é vazio e respeita o limite de tamanho;
- nenhuma palavra com "ãnci", que não existe em português, a não ser que a fonte
  a traga (01/12: o Gemini escreveu "inteligãncia" e "audiãncia"; o texto do
  modelo nunca é corrigido, o item sai com o trecho da fonte).

Limites conhecidos: não pegam números por extenso ("três") nem paráfrases
erradas. Para isso existe o subagente revisor e o teste na amostra fixa.
Uma tradução de nome (US -> Estados Unidos) é reprovada: preferimos o falso
positivo (o item sai "sem resumo") a deixar passar um nome inventado.
"""

import re

from jornal_das_seis.deduplicacao import normalizar_titulo

_NUMERO = re.compile(r"\d+(?:[.,]\d+)*")
_FRASES = re.compile(r"[.!?;:]\s+|\n")
_PALAVRA = re.compile(r"[^\W\d_][\w-]*")


def _numeros(texto: str) -> set[str]:
    achados = set()
    for n in _NUMERO.findall(texto):
        achados.add(n.replace(",", "."))
        achados.add(re.sub(r"\D", "", n))  # 1.000 = 1000
    return achados


def _nomes_proprios(texto: str) -> list[str]:
    nomes = []
    for frase in _FRASES.split(texto):
        palavras = _PALAVRA.findall(frase)
        nomes.extend(p for p in palavras[1:] if p[0].isupper())
    return nomes


def checar_resumo(resumo: str, titulo: str, trecho: str, limite: int) -> list[str]:
    """Lista de motivos de reprovação; lista vazia = aprovado."""
    resumo = resumo.strip()
    if not resumo:
        return ["resumo vazio"]
    motivos = []
    if len(resumo) > limite:
        motivos.append(f"tamanho {len(resumo)} > {limite}")

    fonte = f"{titulo}\n{trecho}"
    numeros_fonte = _numeros(fonte)
    for numero in _NUMERO.findall(resumo):
        if numero.replace(",", ".") not in numeros_fonte and re.sub(r"\D", "", numero) not in (
            numeros_fonte
        ):
            motivos.append(f"número sem apoio na fonte: {numero}")

    palavras_fonte = set(normalizar_titulo(fonte).split())
    for nome in _nomes_proprios(resumo):
        # 21/12: "GPT-Ada" normalizado vira "gpt ada"; basta cada parte estar na fonte.
        partes = normalizar_titulo(nome).split()
        if not partes or not all(parte in palavras_fonte for parte in partes):
            motivos.append(f"nome sem apoio na fonte: {nome}")

    fonte_minuscula = fonte.lower()
    for palavra in _PALAVRA.findall(resumo):
        if "ãnci" in palavra.lower() and palavra.lower() not in fonte_minuscula:
            motivos.append(f"grafia inválida: {palavra}")
    return motivos
