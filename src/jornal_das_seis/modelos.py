"""Modelos de dados que circulam pelo pipeline."""

from datetime import date, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, HttpUrl

# D-010: "resumo" pode ir para o LLM; "titulo" sai só com título + link.
Modo = Literal["resumo", "titulo"]
Idioma = Literal["pt", "en"]


class Secao(StrEnum):
    IA = "ia"
    COMPUTADORES = "computadores"
    TECNOLOGIA = "tecnologia"
    BRASIL = "brasil"
    SAO_PAULO = "sao_paulo"
    CIDADES = "cidades"
    ECONOMIA = "economia"
    FUTEBOL = "futebol"


class Item(BaseModel):
    """Uma notícia normalizada, vinda de qualquer coletor."""

    model_config = ConfigDict(frozen=True)

    id: str
    secao: Secao
    fonte: str
    titulo: str
    link: HttpUrl
    trecho: str
    publicado_em: datetime | None = None
    # Padrão conservador: sem indicação explícita, o item NÃO vai para o LLM.
    modo: Modo = "titulo"
    idioma: Idioma = "pt"


class Indicador(BaseModel):
    """Número oficial (ex.: Selic). Não é notícia: nunca passa pelo LLM."""

    model_config = ConfigDict(frozen=True)

    nome: str
    valor: float
    unidade: str
    data_referencia: date
    fonte: str
    link: HttpUrl


class Resumo(BaseModel):
    """Texto que vai para a edição no lugar do trecho original."""

    model_config = ConfigDict(frozen=True)

    item_id: str
    texto: str
    com_resumo: bool
