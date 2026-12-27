"""A semana, aos domingos (D-046, revisão de 21/12).

- Parágrafos por área fixa, escritos pelo Gemini só com o texto de itens do modo
  "resumo" (D-010) e checados pela fidelidade. Área sem parágrafo aprovado cai
  para até 3 títulos + link, por regra fixa (sem palpite).
- "Também na semana": Computadores e Tecnologia, que só têm fontes do modo
  "título", entram como títulos + link escolhidos por regra fixa, sem LLM.
"""

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Protocol

from jornal_das_seis.estado import RegistroSemana
from jornal_das_seis.modelos import Secao

# Ordem de exibição dos parágrafos.
AREAS = {
    Secao.BRASIL: "Brasil",
    Secao.JUSTICA: "Justiça",
    Secao.MUNDO: "Mundo",
    Secao.SAO_PAULO: "Estado de São Paulo",
    Secao.ECONOMIA: "Economia",
    Secao.CULTURA: "Cultura",
    Secao.IA: "IA",
}
# Seções que só têm fontes do modo "título": nunca vão ao LLM (D-010).
SECOES_DA_LISTA = (Secao.MODELOS_IA, Secao.COMPUTADORES, Secao.TECNOLOGIA, Secao.NEGOCIOS)
ITENS_DA_LISTA = 3


class RedatorSemanal(Protocol):
    def redigir(self, por_area: dict[Secao, list[RegistroSemana]]) -> dict[Secao, str]:
        """Só os parágrafos aprovados; área ausente = cai para a lista."""
        ...


class RedatorIndisponivel:
    """Sem chave do Gemini: todas as áreas saem como lista de títulos."""

    def redigir(self, por_area: dict[Secao, list[RegistroSemana]]) -> dict[Secao, str]:
        return {}


@dataclass
class Semana:
    paragrafos: dict[Secao, str] = field(default_factory=dict)
    reservas: dict[Secao, list[RegistroSemana]] = field(default_factory=dict)
    tambem: dict[Secao, list[RegistroSemana]] = field(default_factory=dict)


def lista_fixa(registros: list[RegistroSemana], n: int = ITENS_DA_LISTA) -> list[RegistroSemana]:
    """Os mais recentes, em rodízio entre fontes (como `selecao.selecionar`)."""
    por_fonte: dict[str, list[RegistroSemana]] = {}
    for r in sorted(registros, key=lambda r: r.data, reverse=True):
        por_fonte.setdefault(r.fonte, []).append(r)
    filas = list(por_fonte.values())
    escolhidos: list[RegistroSemana] = []
    while len(escolhidos) < n and any(filas):
        for fila in filas:
            if fila and len(escolhidos) < n:
                escolhidos.append(fila.pop(0))
    return escolhidos


def montar_semana(registros: list[RegistroSemana], redator: RedatorSemanal) -> Semana:
    por_area = {
        area: [r for r in registros if r.secao == area and r.modo == "resumo" and r.texto]
        for area in AREAS
    }
    por_area = {area: rs for area, rs in por_area.items() if rs}
    paragrafos = redator.redigir(por_area) if por_area else {}
    paragrafos = {a: t for a, t in paragrafos.items() if a in por_area}
    reservas = {a: lista_fixa(rs) for a, rs in por_area.items() if a not in paragrafos}
    tambem = {}
    for secao in SECOES_DA_LISTA:
        da_secao = [r for r in registros if r.secao == secao and r.modo == "titulo"]
        if da_secao:
            tambem[secao] = lista_fixa(da_secao)
    return Semana(paragrafos=paragrafos, reservas=reservas, tambem=tambem)


def periodo(hoje: date) -> tuple[date, date]:
    """De segunda (hoje - 6) a sábado (hoje - 1)."""
    return hoje - timedelta(days=6), hoje - timedelta(days=1)
