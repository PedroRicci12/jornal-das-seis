"""Montagem da edição em blocos e divisão em mensagens (D-023).

Bloco = unidade que nunca é partida (um item, o bloco de indicadores, uma
competição). Cabeçalhos de seção grudam no bloco seguinte, para nunca ficarem
sozinhos no fim de uma mensagem. Formatação do WhatsApp: *negrito*, _itálico_.
"""

import html
import re
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher
from itertools import groupby
from zoneinfo import ZoneInfo

from jornal_das_seis.coletores.normalizacao import cortar
from jornal_das_seis.deduplicacao import normalizar_titulo
from jornal_das_seis.modelos import Indicador, Item, Partida, Resumo, Secao
from jornal_das_seis.semana import AREAS, Semana, periodo

FUSO = ZoneInfo("America/Sao_Paulo")
# D-023: o CallMeBot corta em 768. D-041 (21/11): 700 -> 640, porque o CallMeBot
# às vezes acrescenta um aviso próprio (~60 caracteres) ao fim da mensagem.
LIMITE_MENSAGEM = 640
LIMITE_TEXTO_ITEM = 150
SEPARADOR = "\n\n"
RESERVA_NUMERACAO = len("(99/99) ")
SEM_RESUMO = " _(sem resumo)_"

NOMES_SECOES = {
    Secao.ALERTA: "🔔 Alerta: Nintendo Switch 2 em oferta",
    Secao.IA: "IA",
    Secao.MODELOS_IA: "Modelos de IA",
    Secao.COMPUTADORES: "Computadores",
    Secao.TECNOLOGIA: "Tecnologia",
    Secao.NEGOCIOS: "Negócios",
    Secao.BRASIL: "Brasil",
    Secao.JUSTICA: "Justiça",
    Secao.MUNDO: "Mundo",
    Secao.SAO_PAULO: "Estado de São Paulo",
    Secao.CIDADES: "Cidades",
    Secao.ECONOMIA: "Economia",
    Secao.CULTURA: "Cultura",
    Secao.OFERTAS: "Ofertas (válidas no Brasil)",
    Secao.FUTEBOL: "Futebol",
}
DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
# D-039: canal e narrador não têm fonte gratuita e permitida (pesquisa de
# 18/11); no lugar, dois links fixos, só quando há jogo hoje. A URL fica fora
# do itálico para o WhatsApp não colar o "_" no link.
ONDE_ASSISTIR = (
    "📺 _Onde assistir:_ https://ge.globo.com/agenda/\n"
    "▶️ _Cazé TV ao vivo:_ https://www.youtube.com/@CazeTV/streams"
)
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
    # Revisão da D-046 (21/12): começa uma mensagem nova (a semana sai à parte).
    nova_mensagem: bool = False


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
# Moeda vem antes do valor ("R$ 5,79"). D-036: "5,79 R$ (17/11)" levava HTTP 403
# no CallMeBot, porque "R$ (" cai no filtro de segurança do servidor dele.
PREFIXOS = {"R$"}


def _valor(ind: Indicador, numero: float) -> str:
    valor = f"{numero:.2f}".replace(".", ",")
    return f"{ind.unidade} {valor}" if ind.unidade in PREFIXOS else f"{valor} {ind.unidade}"


def linha_indicador(ind: Indicador) -> str:
    ref = ind.data_referencia
    quando = f"{MESES[ref.month - 1]}/{ref.year}" if ind.mensal else f"{ref:%d/%m/%Y}"
    return f"{ind.nome}: {_valor(ind, ind.valor)} ({quando})"


def linha_semana(ind: Indicador) -> str | None:
    """D-046: início x fim da semana. Série mensal (IPCA) não entra."""
    if ind.mensal or ind.inicio_semana is None or ind.valor_inicio_semana is None:
        return None
    inicio = f"{_valor(ind, ind.valor_inicio_semana)} ({ind.inicio_semana:%d/%m})"
    fim = f"{_valor(ind, ind.valor)} ({ind.data_referencia:%d/%m})"
    return f"{ind.nome}: {inicio} → {fim}"


# Parágrafo longo vira pedaços que cabem numa mensagem, sem partir frase.
TAMANHO_PEDACO = 560
_FIM_DE_FRASE = re.compile(r"(?<=[.!?])\s+")


def _por_frases(texto: str, tamanho: int) -> list[str]:
    pedacos: list[str] = []
    atual = ""
    for frase in _FIM_DE_FRASE.split(texto.strip()):
        candidato = f"{atual} {frase}" if atual else frase
        if atual and len(candidato) > tamanho:
            pedacos.append(atual)
            atual = frase
        else:
            atual = candidato
    if atual:
        pedacos.append(atual)
    return pedacos


def blocos_da_semana(hoje: date, semana: Semana, indicadores: list[Indicador]) -> list[Bloco]:
    """D-046 (revisão de 21/12): a semana numa mensagem própria, com um parágrafo
    por área; área sem parágrafo aprovado sai como lista de títulos."""
    inicio, fim = periodo(hoje)
    blocos = [
        Bloco(f"📰 *A semana* · {inicio:%d/%m} a {fim:%d/%m}", cabecalho=True, nova_mensagem=True)
    ]
    for area, nome in AREAS.items():
        if area in semana.paragrafos:
            pedacos = _por_frases(semana.paragrafos[area], TAMANHO_PEDACO)
            blocos.append(Bloco(f"*{nome}*\n{pedacos[0]}"))
            blocos.extend(Bloco(p) for p in pedacos[1:])
        elif area in semana.reservas:
            blocos.append(Bloco(f"*{nome}*", cabecalho=True))
            blocos.extend(Bloco(f"• *{r.titulo}*\n{r.link}") for r in semana.reservas[area])
    if semana.tambem:
        blocos.append(Bloco("_Também na semana_", cabecalho=True))
        for secao, registros in semana.tambem.items():
            blocos.append(Bloco(f"*{NOMES_SECOES[secao]}*", cabecalho=True))
            blocos.extend(Bloco(f"• *{r.titulo}*\n{r.link}") for r in registros)
    economia = [linha for i in indicadores if (linha := linha_semana(i))]
    if economia:
        blocos.append(Bloco("_Economia: início x fim da semana_\n" + "\n".join(economia)))
    return blocos


# Resumo "quase igual" ao título não acrescenta nada e ocupa espaço (decisão de 12/11).
SIMILARIDADE_MAXIMA = 0.85


def repete_o_titulo(resumo: str, titulo: str) -> bool:
    r, t = normalizar_titulo(resumo), normalizar_titulo(titulo)
    return r in t or SequenceMatcher(None, r, t).ratio() >= SIMILARIDADE_MAXIMA


def _bloco_item(item: Item, resumo: Resumo | None) -> Bloco:
    curto = f"• *{item.titulo}*\n{item.link}"
    if item.modo != "resumo" or not resumo or not resumo.texto:
        return Bloco(curto)
    if repete_o_titulo(resumo.texto, item.titulo):
        return Bloco(curto)
    texto = cortar(resumo.texto, LIMITE_TEXTO_ITEM)
    if not resumo.com_resumo and not resumo.direto:
        texto += SEM_RESUMO
    return Bloco(f"• *{item.titulo}*\n{texto}\n{item.link}", curto=curto)


def montar_blocos(
    hoje: date,
    itens: list[Item],
    resumos: dict[str, Resumo],
    indicadores: list[Indicador],
    partidas: list[Partida],
    falhas: list[str],
    semana: list[Bloco] | None = None,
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
            if any(p.momento == "hoje" for p in partidas):
                conteudo.append(Bloco(ONDE_ASSISTIR))
        if conteudo:  # seção vazia é omitida
            blocos.append(Bloco(f"*{NOMES_SECOES[secao]}*", cabecalho=True))
            blocos.extend(conteudo)
    if semana:  # D-046: só aos domingos
        blocos.extend(semana)
    if falhas:
        blocos.append(Bloco(f"_Fontes indisponíveis hoje: {', '.join(falhas)}_"))
    return blocos


def _unidades(blocos: list[Bloco]) -> list[Bloco]:
    """Gruda cada cabeçalho no bloco seguinte (e leva junto o `nova_mensagem`)."""
    unidades: list[Bloco] = []
    pendente: str | None = None
    nova = False
    for bloco in blocos:
        if bloco.cabecalho:
            nova = nova or bloco.nova_mensagem
            pendente = bloco.texto if pendente is None else f"{pendente}\n{bloco.texto}"
            continue
        if pendente is not None:
            curto = f"{pendente}\n{bloco.curto}" if bloco.curto else None
            bloco = Bloco(
                f"{pendente}\n{bloco.texto}",
                curto=curto,
                nova_mensagem=nova or bloco.nova_mensagem,
            )
            pendente, nova = None, False
        unidades.append(bloco)
    if pendente is not None:
        unidades.append(Bloco(pendente, nova_mensagem=nova))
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


def _pecas(unidades: list[Bloco], capacidade: int) -> list[tuple[str, bool]]:
    """Cada pedaço com a marca de "começa mensagem nova" (só o primeiro da unidade)."""
    return [
        (peca, unidade.nova_mensagem and n == 0)
        for unidade in unidades
        for n, peca in enumerate(_caber(unidade, capacidade))
    ]


def _empacotar(pecas: list[tuple[str, bool]], capacidade: int) -> list[str]:
    mensagens: list[str] = []
    atual = ""
    for peca, nova in pecas:
        if nova and atual:
            mensagens.append(atual)
            atual = ""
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
    inteira = _empacotar(_pecas(unidades, limite), limite)
    if len(inteira) <= 1:
        return inteira
    capacidade = limite - RESERVA_NUMERACAO
    mensagens = _empacotar(_pecas(unidades, capacidade), capacidade)
    total = len(mensagens)
    return [f"({n}/{total}) {m}" for n, m in enumerate(mensagens, start=1)]
