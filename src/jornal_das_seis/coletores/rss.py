"""Coletor RSS/Atom: uma requisição, normalização e janela de tempo."""

from datetime import UTC, datetime, timedelta

import feedparser
import httpx

from jornal_das_seis.coletores.base import JANELA_PADRAO, ErroColeta
from jornal_das_seis.coletores.normalizacao import cortar, gerar_id, limpar_html, link_canonico
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.http import baixar
from jornal_das_seis.modelos import Item


def _data(entrada) -> datetime | None:
    t = entrada.get("published_parsed") or entrada.get("updated_parsed")
    return datetime(*t[:6], tzinfo=UTC) if t else None


class ColetorRSS:
    def __init__(self, fonte: Fonte, janela: timedelta = JANELA_PADRAO) -> None:
        self.fonte = fonte
        self.janela = janela

    def coletar(self, cliente: httpx.Client, agora: datetime) -> list[Item]:
        resposta = baixar(cliente, self.fonte.url)
        if resposta.status_code != 200:
            raise ErroColeta(f"HTTP {resposta.status_code}")
        feed = feedparser.parse(resposta.content)
        if feed.bozo and not feed.entries:
            raise ErroColeta("feed inválido")

        entradas = [(e, _data(e)) for e in feed.entries if e.get("link") and e.get("title")]
        if any(data for _, data in entradas):
            # Só o que está na janela, do mais recente para o mais antigo.
            limite = agora - self.janela
            entradas = [(e, d) for e, d in entradas if d and d >= limite]
            entradas.sort(key=lambda par: par[1], reverse=True)
        # Feed sem nenhuma data: mantém a ordem do próprio feed.
        itens: dict[str, Item] = {}
        for entrada, data in entradas:
            item = self._item(entrada, data)
            itens.setdefault(item.id, item)  # o mesmo link repetido no feed entra uma vez
            if len(itens) == self.fonte.max_itens:
                break
        return list(itens.values())

    def _item(self, entrada, data: datetime | None) -> Item:
        link = link_canonico(entrada["link"])
        trecho = ""
        if self.fonte.modo == "resumo":  # D-010: modo título não guarda conteúdo
            trecho = cortar(limpar_html(entrada.get("summary", "")))
        return Item(
            id=gerar_id(link),
            secao=self.fonte.secao,
            fonte=self.fonte.nome,
            titulo=limpar_html(entrada["title"]),
            link=link,
            trecho=trecho,
            publicado_em=data,
            modo=self.fonte.modo,
            idioma=self.fonte.idioma,
        )
