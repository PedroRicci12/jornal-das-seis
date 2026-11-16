"""Orquestração da edição: coleta → dedup → seleção → resumo → mensagens.

Não grava o estado: os itens só viram "enviados" depois que o envio der certo
(Etapa 7). Se o envio falhar, nada é marcado e a notícia volta amanhã.
"""

from dataclasses import dataclass, field
from datetime import date

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.deduplicacao import deduplicar
from jornal_das_seis.estado import Estado
from jornal_das_seis.filtros import remover_promocoes
from jornal_das_seis.modelos import Item, Resumo
from jornal_das_seis.montagem import (
    LIMITE_MENSAGEM,
    Bloco,
    compactar,
    dividir_mensagens,
    montar_blocos,
)
from jornal_das_seis.resumidor import Resumidor
from jornal_das_seis.selecao import ITENS_POR_SECAO, selecionar
from jornal_das_seis.texto_teste import tamanho_na_url


@dataclass(frozen=True)
class Edicao:
    mensagens: list[str]
    itens: list[Item]  # o que entrou na edição (para registrar no estado após o envio)
    resumos: dict[str, Resumo] = field(default_factory=dict)
    # A edição em blocos: cada canal redivide no próprio limite (Etapa 7)
    blocos: list[Bloco] = field(default_factory=list)
    # D-035: versão compacta do WhatsApp (até 3 partes) e os itens que entraram nela.
    # Vazia = o WhatsApp recebe `blocos` (edições montadas à mão nos testes).
    blocos_whatsapp: list[Bloco] = field(default_factory=list)
    itens_whatsapp: list[Item] = field(default_factory=list)


def gerar_edicao(
    coleta: ResultadoColeta,
    estado: Estado,
    resumidor: Resumidor,
    hoje: date,
    limite: int = LIMITE_MENSAGEM,
    por_secao: int = ITENS_POR_SECAO,
) -> Edicao:
    # D-026: promoções saem antes da seleção, para não ocupar vagas da seção.
    itens = selecionar(remover_promocoes(deduplicar(coleta.itens, estado)), por_secao)
    # Só itens em modo "resumo" vão ao resumidor (D-010).
    resumos = {r.item_id: r for r in resumidor.resumir([i for i in itens if i.modo == "resumo"])}
    blocos = montar_blocos(
        hoje,
        itens,
        resumos,
        coleta.indicadores,
        coleta.partidas,
        [f.fonte for f in coleta.falhas],
    )
    blocos_whatsapp, itens_whatsapp = compactar(
        hoje,
        itens,
        coleta.indicadores,
        coleta.partidas,
        [f.fonte for f in coleta.falhas],
        limite,
    )
    return Edicao(
        mensagens=dividir_mensagens(blocos, limite),
        itens=itens,
        resumos=resumos,
        blocos=blocos,
        blocos_whatsapp=blocos_whatsapp,
        itens_whatsapp=itens_whatsapp,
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
    if edicao.blocos_whatsapp:
        compacta = dividir_mensagens(edicao.blocos_whatsapp, limite)
        partes.append(
            f"===== WhatsApp (compacta, D-035): {len(compacta)} mensagens · "
            f"{len(edicao.itens_whatsapp)} de {len(edicao.itens)} notícias ====="
        )
        partes.extend(compacta)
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
