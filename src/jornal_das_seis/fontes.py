"""Fontes escolhidas (docs/fontes.md).

- Públicas: fontes/fontes.toml (versionado).
- Privadas: as cidades (D-009, D-019), num arquivo FORA do Git. Caminho em
  JORNAL_FONTES_PRIVADAS ou, por padrão, fontes/cidades.local.toml. No
  GitHub Actions, o conteúdo vem do secret FONTES_CIDADES.

Fonte privada nunca aparece pelo nome em log público: usa-se o rótulo
("cidade 1", "cidade 2"...). Configuração inválida falha na carga.
"""

import os
import tomllib
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field

from jornal_das_seis.modelos import Idioma, Modo, Secao

TipoFonte = Literal["rss", "hackernews", "bcb_sgs", "senado_votacoes", "football_data"]
ARQUIVO_PRIVADO_PADRAO = Path("fontes/cidades.local.toml")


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
    mensal: bool = False  # só para indicadores: série mensal (ex.: IPCA)
    competicoes: list[str] = []  # só para football_data (códigos oficiais, D-012)
    cidade: str | None = None  # só em fontes privadas: nome a esconder dos logs
    privada: bool = False
    rotulo: str | None = None

    @property
    def rotulo_publico(self) -> str:
        """Como a fonte aparece em logs públicos."""
        return self.rotulo if self.privada and self.rotulo else self.nome


def carregar_fontes(arquivo: Path) -> list[Fonte]:
    dados = tomllib.loads(arquivo.read_text(encoding="utf-8"))
    return [Fonte(**fonte) for fonte in dados.get("fonte", [])]


def carregar_todas_fontes(publico: Path, privado: Path | None = None) -> list[Fonte]:
    fontes = carregar_fontes(publico)
    if any(f.privada for f in fontes):
        raise ValueError("fonte privada declarada no arquivo público (versionado)")

    privado = privado or Path(os.environ.get("JORNAL_FONTES_PRIVADAS", ARQUIVO_PRIVADO_PADRAO))
    if privado.exists():
        for n, fonte in enumerate(carregar_fontes(privado), start=1):
            tipo = "cidade" if fonte.secao == Secao.CIDADES else "fonte privada"
            fontes.append(fonte.model_copy(update={"privada": True, "rotulo": f"{tipo} {n}"}))
    return fontes


def textos_privados(fontes: list[Fonte]) -> list[str]:
    """Nomes, cidades e endereços das fontes privadas, para o Redator dos logs."""
    textos: set[str] = set()
    for fonte in fontes:
        if not fonte.privada:
            continue
        host = urlsplit(fonte.url).hostname or ""
        textos |= {fonte.nome, fonte.url, host, host.removeprefix("www.")}
        if fonte.cidade:
            textos.add(fonte.cidade)
    return sorted(t for t in textos if t)
