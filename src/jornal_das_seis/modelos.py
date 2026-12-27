"""Modelos de dados que circulam pelo pipeline."""

from datetime import date, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, HttpUrl

# D-010: "resumo" pode ir para o LLM; "titulo" sai só com título + link.
Modo = Literal["resumo", "titulo"]
Idioma = Literal["pt", "en"]


class Secao(StrEnum):
    # D-045: alerta de oferta do Switch 2, criado pelo filtro; primeira para vir no topo
    ALERTA = "alerta"
    IA = "ia"
    MODELOS_IA = "modelos_ia"  # D-049: lançamentos e mudanças de modelos
    COMPUTADORES = "computadores"
    TECNOLOGIA = "tecnologia"
    NEGOCIOS = "negocios"  # D-047
    BRASIL = "brasil"
    JUSTICA = "justica"  # D-047
    MUNDO = "mundo"  # D-047
    SAO_PAULO = "sao_paulo"
    CIDADES = "cidades"
    ECONOMIA = "economia"
    CULTURA = "cultura"  # D-047
    OFERTAS = "ofertas"  # D-042: criada pelo filtro de promoções, nunca por uma fonte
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
    mensal: bool = False  # série mensal: data_referencia é o mês (IPCA de set = 01/09)
    # D-046: primeiro valor da semana (desde segunda), para o resumo de domingo
    inicio_semana: date | None = None
    valor_inicio_semana: float | None = None


class Partida(BaseModel):
    """Jogo de futebol vindo da API. Dado estruturado: nunca passa pelo LLM.

    Placar só existe para jogo encerrado: ausência de placar nunca vira 0 x 0.
    """

    model_config = ConfigDict(frozen=True)

    id: int
    competicao: str  # código oficial (ex.: BSA)
    nome_competicao: str
    mandante: str
    visitante: str
    inicio: datetime  # UTC
    status: str
    momento: Literal["ontem", "hoje"]  # em relação à data de Brasília
    gols_mandante: int | None = None
    gols_visitante: int | None = None


class Resumo(BaseModel):
    """Texto que vai para a edição no lugar do trecho original."""

    model_config = ConfigDict(frozen=True)

    item_id: str
    texto: str
    com_resumo: bool
    direto: bool = False  # D-048: subtítulo curto da fonte, usado como está
