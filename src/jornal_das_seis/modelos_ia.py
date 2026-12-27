"""D-049: o que é notícia de MODELO de IA (lançamento ou mudança), pelo título.

- Fonte oficial (seção "modelos_ia" no fontes.toml): basta citar um modelo com
  versão ou o fim de um modelo/API. O resto do changelog (aplicativo, SDK) sai.
- Outras fontes: além do modelo ou da empresa, o título precisa ter um verbo de
  lançamento ou de mudança; "DeepSeek roda numa RTX 3060" continua em Computadores.
- Caso de uso ("How Mozilla used GPT-6…") não é notícia de modelo.

A regra só lê o título e nada aqui vai ao LLM (D-010).
"""

import re
from collections.abc import Set
from datetime import UTC, datetime
from typing import Literal

from jornal_das_seis.modelos import Item, Secao

Tipo = Literal["lancamento", "mudanca"]

VAGAS = 5
VAGAS_POR_EMPRESA = 2

# Nome de modelo COM versão (ou apelido próprio), por empresa. O hífen de "GPT‑6" às
# vezes é U+2011, então o título passa por `_limpo` antes.
_MODELOS = {
    "Anthropic": r"(?:claude )?(?:opus|sonnet|haiku|fable|mythos) \d[\d.]*"
    r"|claude \d[\d.]*(?! ?d\b)",
    "OpenAI": r"gpt-(?:\d[\w.]*|(?-i:[A-Z][a-z]+)(?:-\d[\d.]*)?)"
    r"(?: (?:astra|terra|luna|cyber))?|sora \d",
    "Google": r"gemini (?:\d[\d.]*|(?:helium|titanium|live|decision|flash|pro|ultra|nano)\b"
    r"(?: \d[\d.]*)?)"
    r"|gemma \d|lyria \d|veo \d|imagen \d|nano banana(?: \d)?",
    "Mistral": r"mistral (?:\d|large|medium|small|nemo)|(?:codestral|devstral|magistral|pixtral)\b",
    "Meta": r"llama \d|muse (?!network)[a-z]+ \d[\d.]*",
    "DeepSeek": r"deepseek[ -]?[vr]\d[\d.]*",
    "Alibaba": r"qwen ?\d[\d.]*",
    "xAI": r"grok[ -]?\d[\d.]*",
    "Moonshot": r"kimi k\d[\d.]*",
    "Zhipu": r"glm-?\d[\d.]*",
    "Microsoft": r"phi-\d|mai-\d",
}
MODELOS = {e: re.compile(rf"\b(?:{p})", re.IGNORECASE) for e, p in _MODELOS.items()}
EMPRESAS = {
    "Anthropic": re.compile(r"\b(?:anthropic|claude)\b", re.IGNORECASE),
    "OpenAI": re.compile(r"\b(?:openai|chatgpt|gpt)\b", re.IGNORECASE),
    "Google": re.compile(r"\b(?:google|deepmind|gemini)\b", re.IGNORECASE),
    "Mistral": re.compile(r"\bmistral\b", re.IGNORECASE),
    "Meta": re.compile(r"\bmeta\b(?! fiscal)", re.IGNORECASE),
    "DeepSeek": re.compile(r"\bdeepseek\b", re.IGNORECASE),
    "Alibaba": re.compile(r"\b(?:alibaba|qwen)\b", re.IGNORECASE),
    "xAI": re.compile(r"\b(?:xai|grok)\b", re.IGNORECASE),
    "Moonshot": re.compile(r"\b(?:moonshot|kimi)\b", re.IGNORECASE),
    "Zhipu": re.compile(r"\b(?:zhipu|z\.ai)\b", re.IGNORECASE),
    "Microsoft": re.compile(r"\bmicrosoft\b", re.IGNORECASE),
}
# "Lyria 4: …", "Nano Banana 3 brings …", "GPT-6.3 Astra in ChatGPT …".
_ABRE_COM_MODELO = re.compile(
    rf"^(?:{'|'.join(_MODELOS.values())})(?::| in | brings )", re.IGNORECASE
)
_MODELO_GENERICO = re.compile(r"\b(?:modelos?|models?)\b", re.IGNORECASE)
_LANCA = re.compile(
    r"\b(?:lan[cç]a\w*|apresenta|anuncia|revela|libera|estreia|chega\w*|turbina"
    r"|launch\w*|releas\w+|introduc\w+|unveil\w*|announc\w+|debuts?|welcome)\b",
    re.IGNORECASE,
)
_ENCERRA = re.compile(
    r"\b(?:retir\w+|deprecat\w+|shut ?down|sunset\w*|aposenta\w*|descontinua\w*|desativa\w*"
    r"|encerra\w*)\b",
    re.IGNORECASE,
)
_MUDA = re.compile(
    r"\b(?:pric(?:e|es|ing)|cheaper|pre[cç]os?|mais barat\w+|atualiza\w*|updat\w+|upgrad\w+)\b",
    re.IGNORECASE,
)
_ALVO_DO_FIM = re.compile(r"\b(?:models?|modelos?|fine-tuning|api)\b", re.IGNORECASE)
_CASO_DE_USO = re.compile(
    r"^how\b|\b(?:used?|uses|using|helps?|helping|sees|gets|roda|runs?|rodar|usa|usou|usando)\b",
    re.IGNORECASE,
)
# O que pode sobrar num título que só anuncia o nome: "Claude Opus 5.6 and Claude Sonnet 5.6".
_LIGACAO = re.compile(r"\b(?:and|e|the|o|nano|flash|mini|pro)\b|[\W\d_]+", re.IGNORECASE)


def _limpo(titulo: str) -> str:
    return re.sub(r"[‐‑–]", "-", titulo).replace("\xa0", " ")


def modelos_citados(titulo: str) -> list[str]:
    texto = _limpo(titulo)
    return [m.group().lower().strip(" .") for p in MODELOS.values() for m in p.finditer(texto)]


def empresa(titulo: str, fonte: str = "") -> str:
    texto = _limpo(titulo)
    for padroes in (MODELOS, EMPRESAS):
        for nome, padrao in padroes.items():
            if padrao.search(texto):
                return nome
    return next((n for n, p in EMPRESAS.items() if p.search(fonte)), fonte)


def classificar(titulo: str, oficial: bool) -> Tipo | None:
    texto = _limpo(titulo)
    if _CASO_DE_USO.search(texto):
        return None
    cita_modelo = any(p.search(texto) for p in MODELOS.values())
    cita_empresa = any(p.search(texto) for p in EMPRESAS.values())
    if _ENCERRA.search(texto):
        if cita_modelo or ((oficial or cita_empresa) and _ALVO_DO_FIM.search(texto)):
            return "mudanca"
        return None
    if cita_modelo:
        resto = texto
        for padrao in MODELOS.values():
            resto = padrao.sub(" ", resto)
        if (
            _LANCA.search(texto)
            or not _LIGACAO.sub("", resto)
            or (oficial and _ABRE_COM_MODELO.search(texto))
        ):
            return "lancamento"
        if oficial or _MUDA.search(texto):
            return "mudanca"
        return None
    if cita_empresa and _MODELO_GENERICO.search(texto):
        if _LANCA.search(texto):
            return "lancamento"
        if _MUDA.search(texto):
            return "mudanca"
    return None


# Só estas seções cedem notícia de modelo; uma de Brasil ou Economia fica onde está.
_ORIGENS = (Secao.IA, Secao.COMPUTADORES, Secao.TECNOLOGIA, Secao.NEGOCIOS)
_SEM_DATA = datetime.min.replace(tzinfo=UTC)


def ja_lancados(titulos: list[str]) -> set[str]:
    """Modelos cujo lançamento já saiu numa edição (títulos guardados no estado)."""
    return {
        modelo
        for titulo in titulos
        if classificar(titulo, oficial=True) == "lancamento"
        for modelo in modelos_citados(titulo)
    }


def _repete_lancamento(titulo: str, oficial: bool, lancados: Set[str]) -> bool:
    citados = modelos_citados(titulo)
    return bool(citados) and (
        citados[0] in lancados and classificar(titulo, oficial) == "lancamento"
    )


def separar_modelos(itens: list[Item], lancados: Set[str] = frozenset()) -> list[Item]:
    """Notícia de modelo vira "Modelos de IA" (só título, nunca vai ao LLM); o que
    sobra do changelog oficial e o lançamento já entregue saem da edição."""
    resultado: list[Item] = []
    for item in itens:
        oficial = item.secao == Secao.MODELOS_IA
        if (oficial or item.secao in _ORIGENS) and _repete_lancamento(
            item.titulo, oficial, lancados
        ):
            continue
        if item.secao == Secao.MODELOS_IA:
            if classificar(item.titulo, oficial=True):
                resultado.append(item)
        elif item.secao in _ORIGENS and classificar(item.titulo, oficial=False):
            resultado.append(item.model_copy(update={"secao": Secao.MODELOS_IA, "modo": "titulo"}))
        else:
            resultado.append(item)
    return resultado


def selecionar_modelos(itens: list[Item]) -> list[Item]:
    """Lançamentos primeiro, depois os mais recentes; até 2 por empresa e 5 no total."""
    recentes = sorted(itens, key=lambda i: i.publicado_em or _SEM_DATA, reverse=True)
    tipos = {i.id: classificar(i.titulo, oficial=True) for i in recentes}
    recentes.sort(key=lambda i: tipos[i.id] != "lancamento")  # estável: mantém a data
    escolhidos: list[Item] = []
    por_empresa: dict[str, int] = {}
    lancados: set[str] = set()
    for item in recentes:
        dona = empresa(item.titulo, item.fonte)
        citados = modelos_citados(item.titulo)
        # O mesmo lançamento no blog e nas notas de versão ocupa uma vaga só.
        repetido = tipos[item.id] == "lancamento" and citados and citados[0] in lancados
        if repetido or por_empresa.get(dona, 0) == VAGAS_POR_EMPRESA:
            continue
        if tipos[item.id] == "lancamento":
            lancados.update(citados)
        por_empresa[dona] = por_empresa.get(dona, 0) + 1
        escolhidos.append(item)
        if len(escolhidos) == VAGAS:
            break
    return escolhidos
