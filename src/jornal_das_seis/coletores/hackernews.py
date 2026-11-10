"""Hacker News pela API oficial (Firebase).

A API exige 1 requisição para a lista + 1 por item (D-014): limitamos ao
max_itens da fonte. Só título + link (modo título).
"""

from datetime import UTC, datetime

import httpx

from jornal_das_seis.coletores.base import ErroColeta
from jornal_das_seis.coletores.normalizacao import gerar_id, limpar_html, link_canonico
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.http import baixar
from jornal_das_seis.modelos import Item

DISCUSSAO = "https://news.ycombinator.com/item?id={}"


class ColetorHackerNews:
    def __init__(self, fonte: Fonte) -> None:
        self.fonte = fonte

    def coletar(self, cliente: httpx.Client, agora: datetime) -> list[Item]:
        base = self.fonte.url.rstrip("/")
        resposta = baixar(cliente, f"{base}/topstories.json")
        if resposta.status_code != 200:
            raise ErroColeta(f"HTTP {resposta.status_code}")

        itens = []
        for item_id in resposta.json()[: self.fonte.max_itens]:
            detalhe = baixar(cliente, f"{base}/item/{item_id}.json")
            dados = detalhe.json() if detalhe.status_code == 200 else None
            if not dados or not dados.get("title"):
                continue  # um item com problema não derruba a fonte
            link = link_canonico(dados.get("url") or DISCUSSAO.format(item_id))
            itens.append(
                Item(
                    id=gerar_id(link),
                    secao=self.fonte.secao,
                    fonte=self.fonte.nome,
                    titulo=limpar_html(dados["title"]),
                    link=link,
                    trecho="",
                    publicado_em=datetime.fromtimestamp(dados["time"], tz=UTC)
                    if dados.get("time")
                    else None,
                    modo=self.fonte.modo,
                    idioma=self.fonte.idioma,
                )
            )
        return itens
