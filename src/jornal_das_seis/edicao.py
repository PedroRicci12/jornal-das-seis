"""Orquestração da edição: coleta → dedup → seleção → resumo → mensagens.

Não grava o estado: os itens só viram "enviados" depois que o envio der certo
(Etapa 7). Se o envio falhar, nada é marcado e a notícia volta amanhã.
"""

from dataclasses import dataclass
from datetime import date

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.deduplicacao import deduplicar
from jornal_das_seis.estado import Estado
from jornal_das_seis.modelos import Item
from jornal_das_seis.montagem import LIMITE_MENSAGEM, dividir_mensagens, montar_blocos
from jornal_das_seis.resumidor import Resumidor
from jornal_das_seis.selecao import ITENS_POR_SECAO, selecionar
from jornal_das_seis.texto_teste import tamanho_na_url


@dataclass(frozen=True)
class Edicao:
    mensagens: list[str]
    itens: list[Item]  # o que entrou na edição (para registrar no estado após o envio)


def gerar_edicao(
    coleta: ResultadoColeta,
    estado: Estado,
    resumidor: Resumidor,
    hoje: date,
    limite: int = LIMITE_MENSAGEM,
    por_secao: int = ITENS_POR_SECAO,
) -> Edicao:
    itens = selecionar(deduplicar(coleta.itens, estado), por_secao)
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
    return Edicao(mensagens=dividir_mensagens(blocos, limite), itens=itens)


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
