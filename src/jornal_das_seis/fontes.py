"""Fontes escolhidas (docs/fontes.md) carregadas de fontes/fontes.toml.

Configuração inválida falha na carga, antes de qualquer requisição.
"""

import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from jornal_das_seis.modelos import Idioma, Modo, Secao

TipoFonte = Literal["rss", "hackernews", "bcb_sgs"]


class Fonte(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    secao: Secao
    nome: str
    tipo: TipoFonte
    url: str
    modo: Modo
    idioma: Idioma
    max_itens: int = Field(default=10, ge=1, le=50)
    unidade: str | None = None  # só para indicadores (bcb_sgs)


def carregar_fontes(arquivo: Path) -> list[Fonte]:
    dados = tomllib.loads(arquivo.read_text(encoding="utf-8"))
    return [Fonte(**fonte) for fonte in dados.get("fonte", [])]
