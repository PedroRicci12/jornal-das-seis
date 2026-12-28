"""Orquestração da edição: coleta → dedup → seleção → resumo → mensagens.

Não grava o estado: os itens só viram "enviados" depois que o envio der certo
(Etapa 7). Se o envio falhar, nada é marcado e a notícia volta amanhã.
"""

from dataclasses import dataclass, field
from datetime import date

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.deduplicacao import deduplicar
from jornal_das_seis.editorias import corrigir_secoes
from jornal_das_seis.estado import Estado
from jornal_das_seis.filtros import tratar_promocoes
from jornal_das_seis.modelos import Item, Resumo, Secao
from jornal_das_seis.modelos_ia import ja_lancados, separar_modelos
from jornal_das_seis.montagem import (
    LIMITE_MENSAGEM,
    Bloco,
    blocos_da_semana,
    dividir_mensagens,
    montar_blocos,
)
from jornal_das_seis.resumidor import Resumidor
from jornal_das_seis.selecao import ITENS_POR_SECAO, selecionar
from jornal_das_seis.semana import RedatorSemanal, montar_semana
from jornal_das_seis.texto_teste import tamanho_na_url

DOMINGO = 6


@dataclass(frozen=True)
class Edicao:
    mensagens: list[str]
    itens: list[Item]  # o que entrou na edição (para registrar no estado após o envio)
    resumos: dict[str, Resumo] = field(default_factory=dict)
    # A edição em blocos: cada canal redivide no próprio limite (Etapa 7)
    blocos: list[Bloco] = field(default_factory=list)


def gerar_edicao(
    coleta: ResultadoColeta,
    estado: Estado,
    resumidor: Resumidor,
    hoje: date,
    limite: int = LIMITE_MENSAGEM,
    por_secao: int = ITENS_POR_SECAO,
    redator_semana: RedatorSemanal | None = None,
    domingo: bool | None = None,
) -> Edicao:
    """`domingo` força (ou impede) o bloco da semana; padrão: o dia da semana de `hoje`."""
    # D-026/D-042: antes da seleção, a promoção brasileira vai para "Ofertas" (sem
    # ocupar vaga da seção de origem) e a estrangeira ou sem sinal sai.
    # D-049: notícia de modelo de IA vai para a seção própria, também antes da seleção.
    lancados = ja_lancados([r.titulo for r in estado.semana if r.secao == Secao.MODELOS_IA])
    # D-050: primeiro a seção certa, pela editoria do link.
    ineditos = corrigir_secoes(deduplicar(coleta.itens, estado))
    novos = separar_modelos(tratar_promocoes(ineditos), lancados)
    itens = selecionar(novos, por_secao)
    # Só itens em modo "resumo" vão ao resumidor (D-010).
    resumos = {r.item_id: r for r in resumidor.resumir([i for i in itens if i.modo == "resumo"])}
    eh_domingo = hoje.weekday() == DOMINGO if domingo is None else domingo
    semana = None
    if eh_domingo and redator_semana is not None:
        resumo_semana = montar_semana(estado.da_semana(hoje), redator_semana)
        semana = blocos_da_semana(hoje, resumo_semana, coleta.indicadores)
    blocos = montar_blocos(
        hoje,
        itens,
        resumos,
        coleta.indicadores,
        coleta.partidas,
        [f.fonte for f in coleta.falhas],
        semana=semana,
    )
    return Edicao(
        mensagens=dividir_mensagens(blocos, limite),
        itens=itens,
        resumos=resumos,
        blocos=blocos,
    )


def formatar_edicao(edicao: Edicao, limite: int) -> str:
    """Saída do comando `edicao` / `/edicao-teste`: cada mensagem com o tamanho."""
    partes = []
    total = len(edicao.mensagens)
    for n, mensagem in enumerate(edicao.mensagens, start=1):
        tamanho = len(mensagem)
        aviso = "  ⚠️ ACIMA DO LIMITE" if tamanho > limite else ""
        partes.append(
            f"----- mensagem {n}/{total} · {tamanho} caracteres"
            f" · {tamanho_na_url(mensagem)} na URL{aviso} -----\n{mensagem}"
        )
    maior = max((len(m) for m in edicao.mensagens), default=0)
    sem_resumo = sum(m.count("(sem resumo)") for m in edicao.mensagens)
    partes.append(
        f"===== {len(edicao.itens)} itens · {total} mensagens · maior: {maior}/{limite}"
        f" · itens sem resumo: {sem_resumo} · nada foi enviado nem gravado ====="
    )
    return "\n\n".join(partes) + "\n"


QUEBRA = chr(10)


def exportar_fontes(edicao: Edicao) -> str:
    """Título, trecho da fonte e resumo de cada item, para o subagente revisor.
    Gravado só em arquivo local temporário (scratchpad), nunca no repositório."""
    partes = ["# Itens da edição: fonte x resumo"]
    for item in edicao.itens:
        resumo = edicao.resumos.get(item.id)
        if resumo is None or not resumo.com_resumo:
            continue  # sem resumo do LLM: nada a revisar
        partes.append(
            QUEBRA.join(
                [
                    f"## {item.id}",
                    f"- Fonte: {item.fonte}",
                    f"- Título: {item.titulo}",
                    f"- Trecho da fonte: {item.trecho}",
                    f"- Resumo do LLM: {resumo.texto}",
                ]
            )
        )
    return (QUEBRA * 2).join(partes) + QUEBRA
