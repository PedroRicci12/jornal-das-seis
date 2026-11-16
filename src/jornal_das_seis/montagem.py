"""Montagem da edição em blocos e divisão em mensagens (D-023).

Bloco = unidade que nunca é partida (um item, o bloco de indicadores, uma
competição). Cabeçalhos de seção grudam no bloco seguinte, para nunca ficarem
sozinhos no fim de uma mensagem. Formatação do WhatsApp: *negrito*, _itálico_.
"""

import html
import re
from collections import Counter
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from itertools import groupby
from zoneinfo import ZoneInfo

from jornal_das_seis.coletores.normalizacao import cortar
from jornal_das_seis.deduplicacao import normalizar_titulo
from jornal_das_seis.modelos import Indicador, Item, Partida, Resumo, Secao

FUSO = ZoneInfo("America/Sao_Paulo")
LIMITE_MENSAGEM = 700  # D-023: provisório; o teste do CallMeBot cortou em 767
LIMITE_TEXTO_ITEM = 150
SEPARADOR = "\n\n"
RESERVA_NUMERACAO = len("(99/99) ")
SEM_RESUMO = " _(sem resumo)_"

NOMES_SECOES = {
    Secao.IA: "IA",
    Secao.COMPUTADORES: "Computadores",
    Secao.TECNOLOGIA: "Tecnologia",
    Secao.BRASIL: "Brasil",
    Secao.SAO_PAULO: "Estado de São Paulo",
    Secao.CIDADES: "Cidades",
    Secao.ECONOMIA: "Economia",
    Secao.FUTEBOL: "Futebol",
}
DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
STATUS_PT = {
    "POSTPONED": "adiado",
    "CANCELLED": "cancelado",
    "SUSPENDED": "suspenso",
    "IN_PLAY": "em andamento",
    "PAUSED": "intervalo",
    "AWARDED": "resultado definido fora de campo",
}


_NEGRITO = re.compile(r"\*(\S(?:[^*\n]*?\S)?)\*")
# Itálico só fora de palavras/URLs: "a_b_c" num link não vira tag.
_ITALICO = re.compile(r"(?<![\w/])_(\S(?:[^_\n]*?\S)?)_(?![\w/])")


def para_html(texto: str) -> str:
    """Formatação do WhatsApp -> parse_mode HTML do Telegram (D-032).

    Primeiro escapa & < > (exigência da documentação do Telegram), depois
    converte *negrito* e _itálico_.
    """
    seguro = html.escape(texto, quote=False)
    seguro = _NEGRITO.sub(r"<b>\1</b>", seguro)
    return _ITALICO.sub(r"<i>\1</i>", seguro)


@dataclass(frozen=True)
class Bloco:
    texto: str
    curto: str | None = None  # versão sem o texto do resumo, se o bloco não couber
    cabecalho: bool = False


def linha_partida(p: Partida) -> str:
    hora = p.inicio.astimezone(FUSO).strftime("%H:%M")
    prefixo = "Ontem" if p.momento == "ontem" else f"Hoje {hora}"
    if p.gols_mandante is not None and p.gols_visitante is not None:
        jogo = f"{p.mandante} {p.gols_mandante} x {p.gols_visitante} {p.visitante}"
    else:
        jogo = f"{p.mandante} x {p.visitante}"  # sem placar: nunca "0 x 0"
    extra = STATUS_PT.get(p.status)
    return f"{prefixo}: {jogo}" + (f" ({extra})" if extra else "")


MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def linha_indicador(ind: Indicador) -> str:
    valor = f"{ind.valor:.2f}".replace(".", ",")
    ref = ind.data_referencia
    quando = f"{MESES[ref.month - 1]}/{ref.year}" if ind.mensal else f"{ref:%d/%m/%Y}"
    return f"{ind.nome}: {valor} {ind.unidade} ({quando})"


# Resumo "quase igual" ao título não acrescenta nada e ocupa espaço (decisão de 12/11).
SIMILARIDADE_MAXIMA = 0.85


def _repete_o_titulo(resumo: str, titulo: str) -> bool:
    r, t = normalizar_titulo(resumo), normalizar_titulo(titulo)
    return r in t or SequenceMatcher(None, r, t).ratio() >= SIMILARIDADE_MAXIMA


def _bloco_item(item: Item, resumo: Resumo | None) -> Bloco:
    curto = f"• *{item.titulo}*\n{item.link}"
    if item.modo != "resumo" or not resumo or not resumo.texto:
        return Bloco(curto)
    if _repete_o_titulo(resumo.texto, item.titulo):
        return Bloco(curto)
    texto = cortar(resumo.texto, LIMITE_TEXTO_ITEM)
    if not resumo.com_resumo:
        texto += SEM_RESUMO
    return Bloco(f"• *{item.titulo}*\n{texto}\n{item.link}", curto=curto)


def montar_blocos(
    hoje: date,
    itens: list[Item],
    resumos: dict[str, Resumo],
    indicadores: list[Indicador],
    partidas: list[Partida],
    falhas: list[str],
) -> list[Bloco]:
    blocos = [Bloco(f"*Jornal das Seis* · {DIAS[hoje.weekday()]}, {hoje:%d/%m/%Y}")]
    for secao in Secao:
        da_secao = [i for i in itens if i.secao == secao]
        conteudo: list[Bloco] = []
        if secao == Secao.ECONOMIA and indicadores:
            conteudo.append(Bloco("\n".join(linha_indicador(i) for i in indicadores)))
        conteudo.extend(_bloco_item(i, resumos.get(i.id)) for i in da_secao)
        if secao == Secao.FUTEBOL:
            ordenadas = sorted(partidas, key=lambda p: (p.nome_competicao, p.inicio))
            for nome, grupo in groupby(ordenadas, key=lambda p: p.nome_competicao):
                linhas = [f"_{nome}_", *(linha_partida(p) for p in grupo)]
                conteudo.append(Bloco("\n".join(linhas)))
        if conteudo:  # seção vazia é omitida
            blocos.append(Bloco(f"*{NOMES_SECOES[secao]}*", cabecalho=True))
            blocos.extend(conteudo)
    if falhas:
        blocos.append(Bloco(f"_Fontes indisponíveis hoje: {', '.join(falhas)}_"))
    return blocos


def _unidades(blocos: list[Bloco]) -> list[Bloco]:
    """Gruda cada cabeçalho no bloco seguinte."""
    unidades: list[Bloco] = []
    pendente: str | None = None
    for bloco in blocos:
        if bloco.cabecalho:
            pendente = bloco.texto if pendente is None else f"{pendente}\n{bloco.texto}"
            continue
        if pendente is not None:
            curto = f"{pendente}\n{bloco.curto}" if bloco.curto else None
            bloco = Bloco(f"{pendente}\n{bloco.texto}", curto=curto)
            pendente = None
        unidades.append(bloco)
    if pendente is not None:
        unidades.append(Bloco(pendente))
    return unidades


def _caber(bloco: Bloco, capacidade: int) -> list[str]:
    """O bloco inteiro; senão, a versão curta; senão, quebrado em linhas."""
    if len(bloco.texto) <= capacidade:
        return [bloco.texto]
    if bloco.curto and len(bloco.curto) <= capacidade:
        return [bloco.curto]
    pedacos: list[str] = []
    atual = ""
    for linha in (bloco.curto or bloco.texto).split("\n"):
        while len(linha) > capacidade:
            if atual:
                pedacos.append(atual)
                atual = ""
            pedacos.append(linha[:capacidade])
            linha = linha[capacidade:]
        candidato = f"{atual}\n{linha}" if atual else linha
        if len(candidato) <= capacidade:
            atual = candidato
        else:
            pedacos.append(atual)
            atual = linha
    if atual:
        pedacos.append(atual)
    return pedacos


def _empacotar(pecas: list[str], capacidade: int) -> list[str]:
    mensagens: list[str] = []
    atual = ""
    for peca in pecas:
        candidato = f"{atual}{SEPARADOR}{peca}" if atual else peca
        if len(candidato) <= capacidade:
            atual = candidato
        else:
            mensagens.append(atual)
            atual = peca
    if atual:
        mensagens.append(atual)
    return mensagens


def dividir_mensagens(blocos: list[Bloco], limite: int = LIMITE_MENSAGEM) -> list[str]:
    """Toda mensagem fica com no máximo `limite` caracteres, numeração incluída."""
    unidades = _unidades(blocos)
    inteira = _empacotar([p for u in unidades for p in _caber(u, limite)], limite)
    if len(inteira) <= 1:
        return inteira
    capacidade = limite - RESERVA_NUMERACAO
    mensagens = _empacotar([p for u in unidades for p in _caber(u, capacidade)], capacidade)
    total = len(mensagens)
    return [f"({n}/{total}) {m}" for n, m in enumerate(mensagens, start=1)]


# --- D-035: edição compacta do WhatsApp -----------------------------------------
# O CallMeBot recusou (HTTP 403) a 5ª a 8ª mensagem em todas as edições reais de
# 12 a 16/11, com qualquer intervalo. A edição do WhatsApp cabe em 3 partes; a
# completa vai sempre pelo Telegram.
MAX_PARTES_WHATSAPP = 3


def rodape_omitidos(omitidos: list[Item]) -> str | None:
    """Quantas notícias de cada seção ficaram só no Telegram (nunca o título)."""
    if not omitidos:
        return None
    contagem = Counter(i.secao for i in omitidos)
    partes = [f"+{contagem[s]} em {NOMES_SECOES[s]}" for s in Secao if contagem[s]]
    return f"📲 _No Telegram: {', '.join(partes)} (edição completa com resumos)_"


def compactar(
    hoje: date,
    itens: list[Item],
    indicadores: list[Indicador],
    partidas: list[Partida],
    falhas: list[str],
    limite: int = LIMITE_MENSAGEM,
    max_partes: int = MAX_PARTES_WHATSAPP,
) -> tuple[list[Bloco], list[Item]]:
    """Versão do WhatsApp: título + link, notícias em rodízio por seção (a 1ª de
    cada seção, depois a 2ª...), enquanto couber em `max_partes`. Indicadores e
    futebol ficam sempre; o rodapé diz o que ficou só no Telegram."""

    def montar(ids: set[str]) -> list[Bloco]:
        escolhidos = [i for i in itens if i.id in ids]
        # sem resumos: _bloco_item cai na versão curta (título + link)
        blocos = montar_blocos(hoje, escolhidos, {}, indicadores, partidas, falhas)
        rodape = rodape_omitidos([i for i in itens if i.id not in ids])
        return blocos + [Bloco(rodape)] if rodape else blocos

    por_secao = [[i for i in itens if i.secao == secao] for secao in Secao]
    incluidos: set[str] = set()
    for posicao in range(max((len(f) for f in por_secao), default=0)):
        rodada = [fila[posicao] for fila in por_secao if posicao < len(fila)]
        coube_toda = True
        for item in rodada:
            tentativa = incluidos | {item.id}
            if len(dividir_mensagens(montar(tentativa), limite)) <= max_partes:
                incluidos = tentativa
            else:
                coube_toda = False
        # Se alguma notícia desta rodada não coube, para aqui: nenhuma seção
        # ganha a próxima notícia enquanto outra ficou sem a desta rodada.
        if not coube_toda:
            break
    return montar(incluidos), [i for i in itens if i.id in incluidos]
