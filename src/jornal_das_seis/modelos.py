"""Modelos de dados que circulam pelo pipeline."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, HttpUrl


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


class Resumo(BaseModel):
    """Texto que vai para a edição no lugar do trecho original."""

    model_config = ConfigDict(frozen=True)

    item_id: str
    texto: str
    com_resumo: bool
