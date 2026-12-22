"""Resumidor com o Gemini no plano gratuito (D-025 a D-028), via HTTP direto.

- Interactions API (POST /v1beta/interactions, cabeçalho Api-Revision).
- Chave no cabeçalho x-goog-api-key, nunca na URL.
- Saída estruturada (JSON Schema) E validação de novo com Pydantic aqui.
- Formato real da resposta (sondado em 11/11/2026): o texto vem em
  steps[type="model_output"].content[type="text"].text; há também um passo
  "thought" sem texto, ignorado. O `output_text` da documentação é do SDK.
- Cada resumo tem as entidades HTML decodificadas (02/12) e passa pelas
  checagens locais de fidelidade (fidelidade.py).
- NADA derruba a edição: cota esgotada (429), erro, timeout ou resposta
  inválida fazem os itens voltarem ao trecho da fonte, marcado "sem resumo".
"""

import html
import json
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib.resources import files

import httpx
from pydantic import BaseModel, SecretStr, ValidationError

from jornal_das_seis.estado import RegistroSemana
from jornal_das_seis.fidelidade import checar_resumo
from jornal_das_seis.http import USER_AGENT
from jornal_das_seis.modelos import Item, Resumo, Secao
from jornal_das_seis.resumidor import sem_llm, trecho_direto

URL = "https://generativelanguage.googleapis.com/v1beta/interactions"
API_REVISION = "2026-05-20"
MODELO = "gemini-3.5-flash-lite"
LIMITE_RESUMO = 150  # D-027 (configurável)
ITENS_POR_LOTE = 15
TIMEOUT = 60.0
# D-041 (21/11: HTTP 503 deixou as 10 notícias sem resumo): erro temporário
# ganha 1 nova tentativa depois de 30 s. 429 (cota) não: tentar de novo não resolve.
STATUS_TEMPORARIOS = {500, 502, 503, 504}
ESPERA_NOVA_TENTATIVA = 30.0
VERSAO_PROMPT = "resumo_v1"

log = logging.getLogger("jornal_das_seis.resumo")

SCHEMA = {
    "type": "object",
    "properties": {
        "itens": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "resumo": {"type": ["string", "null"]},
                },
                "required": ["id", "resumo"],
            },
        }
    },
    "required": ["itens"],
}


class _ItemResposta(BaseModel):
    id: str
    resumo: str | None


class _Resposta(BaseModel):
    itens: list[_ItemResposta]


@dataclass
class MetricasResumo:
    modelo: str = MODELO
    requisicoes: int = 0
    tokens_entrada: int = 0
    tokens_saida: int = 0
    resumidos: int = 0
    sem_resumo: int = 0
    diretos: int = 0  # D-048: subtítulo da fonte, sem LLM
    motivos: list[str] = field(default_factory=list)


class ErroResumo(Exception):
    """Falha de uma chamada; a mensagem nunca contém a chave nem a URL."""

    def __init__(self, mensagem: str, temporario: bool = False) -> None:
        super().__init__(mensagem)
        self.temporario = temporario


def _prompt(itens: list[Item], limite: int) -> str:
    modelo = files("jornal_das_seis.prompts").joinpath(f"{VERSAO_PROMPT}.md").read_text("utf-8")
    dados = [{"id": i.id, "titulo": i.titulo, "trecho": i.trecho} for i in itens]
    return modelo.format(limite=limite, itens=json.dumps(dados, ensure_ascii=False))


def _postar(
    cliente: httpx.Client,
    chave: SecretStr,
    modelo: str,
    prompt: str,
    schema: dict,
    metricas: MetricasResumo,
) -> str:
    """Uma chamada à Interactions API com saída JSON; devolve o texto do modelo.
    Compartilhada pelo resumidor e pelo seletor da semana (D-046). Os erros nunca
    trazem a chave nem a URL."""
    corpo = {
        "model": modelo,
        "input": prompt,
        "response_format": {"type": "text", "mime_type": "application/json", "schema": schema},
    }
    cabecalhos = {
        "x-goog-api-key": chave.get_secret_value(),
        "Api-Revision": API_REVISION,
        "User-Agent": USER_AGENT,
    }
    metricas.requisicoes += 1
    try:
        resposta = cliente.post(URL, json=corpo, headers=cabecalhos, timeout=TIMEOUT)
    except httpx.HTTPError as erro:
        raise ErroResumo(f"falha de rede ({type(erro).__name__})", temporario=True) from None
    if resposta.status_code == 429:
        raise ErroResumo("cota esgotada (HTTP 429)")
    if resposta.status_code != 200:
        raise ErroResumo(
            f"HTTP {resposta.status_code}",
            temporario=resposta.status_code in STATUS_TEMPORARIOS,
        )
    try:
        dados = resposta.json()
        uso = dados.get("usage") or {}
        metricas.tokens_entrada += int(uso.get("total_input_tokens", 0))
        metricas.tokens_saida += int(uso.get("total_output_tokens", 0))
        return "".join(
            parte["text"]
            for passo in dados["steps"]
            if passo.get("type") == "model_output"
            for parte in passo.get("content", [])
            if parte.get("type") == "text"
        )
    except ValueError, KeyError, TypeError:
        raise ErroResumo("resposta inválida") from None


class ResumidorGemini:
    def __init__(
        self,
        chave: SecretStr,
        cliente: httpx.Client,
        modelo: str = MODELO,
        limite: int = LIMITE_RESUMO,
        lote: int = ITENS_POR_LOTE,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        self._esperar = esperar
        self._chave = chave
        self._cliente = cliente
        self.modelo = modelo
        self.limite = limite
        self.lote = lote
        self.metricas = MetricasResumo(modelo=modelo)
        # id -> (resumo bruto do modelo, motivos de reprovação): para a avaliação de fidelidade
        self.avaliacao: dict[str, tuple[str | None, list[str]]] = {}

    def resumir(self, itens: list[Item]) -> list[Resumo]:
        """Um Resumo por item, na mesma ordem. Só itens do modo resumo vão ao LLM."""
        com_trecho = [i for i in itens if i.modo == "resumo" and i.trecho]
        resumiveis = [i for i in com_trecho if trecho_direto(i) is None]
        self.metricas.diretos += len(com_trecho) - len(resumiveis)
        textos: dict[str, str] = {}
        for inicio in range(0, len(resumiveis), self.lote):
            lote = resumiveis[inicio : inicio + self.lote]
            try:
                textos |= self._chamar_com_nova_tentativa(lote)
            except ErroResumo as erro:
                self._motivo(str(erro))

        resumos = []
        for item in itens:
            texto = textos.get(item.id)
            if texto is None:
                resumos.append(sem_llm(item))
                if item in resumiveis:
                    self.metricas.sem_resumo += 1
                continue
            self.metricas.resumidos += 1
            resumos.append(Resumo(item_id=item.id, texto=texto, com_resumo=True))
        log.info(
            "resumo: %s, %d requisições, %d tokens de entrada, %d de saída, "
            "%d resumidos, %d diretos da fonte, %d sem resumo%s",
            self.metricas.modelo,
            self.metricas.requisicoes,
            self.metricas.tokens_entrada,
            self.metricas.tokens_saida,
            self.metricas.resumidos,
            self.metricas.diretos,
            self.metricas.sem_resumo,
            # Os motivos nunca trazem a chave nem a URL (só status e tipo do erro).
            f"; falhas: {'; '.join(self.metricas.motivos)}" if self.metricas.motivos else "",
        )
        return resumos

    def _motivo(self, motivo: str) -> None:
        if motivo not in self.metricas.motivos:
            self.metricas.motivos.append(motivo)

    def _chamar_com_nova_tentativa(self, lote: list[Item]) -> dict[str, str]:
        try:
            return self._chamar(lote)
        except ErroResumo as erro:
            if not erro.temporario:
                raise
            log.warning("resumo: nova tentativa 1/1 em %.0f s (%s)", ESPERA_NOVA_TENTATIVA, erro)
            self._esperar(ESPERA_NOVA_TENTATIVA)
        return self._chamar(lote)

    def _chamar(self, lote: list[Item]) -> dict[str, str]:
        texto = _postar(
            self._cliente,
            self._chave,
            self.modelo,
            _prompt(lote, self.limite),
            SCHEMA,
            self.metricas,
        )
        try:
            saida = _Resposta.model_validate_json(texto)
        except ValueError, ValidationError:
            raise ErroResumo("resposta inválida") from None

        pedidos = {i.id: i for i in lote}
        aprovados: dict[str, str] = {}
        for item_resposta in saida.itens:
            item = pedidos.get(item_resposta.id)
            if item is None or item.id in aprovados:
                self._motivo("id inesperado ou repetido na resposta")
                continue
            # 22/12: o modelo também devolve "null" como TEXTO, que passava nas checagens.
            bruto = (item_resposta.resumo or "").strip(" .\n").lower()
            if bruto in {"", "null", "none"}:
                self._motivo("modelo devolveu null")
                self.avaliacao[item.id] = (None, ["modelo devolveu null"])
                continue
            # 02/12: o modelo às vezes escreve entidades HTML ("cria&ccedil;&atilde;o",
            # "Eun&iacute;cio"). Decodificar não muda palavras nem sentido, e as
            # checagens passam a ver o texto que vai para a edição.
            texto = html.unescape(item_resposta.resumo)
            motivos = checar_resumo(texto, item.titulo, item.trecho, self.limite)
            self.avaliacao[item.id] = (texto, motivos)
            if motivos:
                for m in motivos:
                    self._motivo(m)
                continue
            aprovados[item.id] = texto.strip()
        return aprovados


# --- D-046 (revisão de 21/12): parágrafos da semana (domingo) ----------------------
# Escolha do dono depois da revisão de fidelidade: o Gemini só ESCOLHE e ordena os
# itens de cada área; o parágrafo é montado com os resumos diários que já passaram
# pela fidelidade (ou o título, se o item saiu sem resumo). Nenhum texto novo.

VERSAO_PROMPT_SEMANA = "semana_v2"
ITENS_POR_PARAGRAFO = 3
SCHEMA_SEMANA = {
    "type": "object",
    "properties": {
        "escolhas": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "area": {"type": "string"},
                    "ids": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["area", "ids"],
            },
        }
    },
    "required": ["escolhas"],
}


class _Escolha(BaseModel):
    area: str
    ids: list[str]


class _RespostaSemana(BaseModel):
    escolhas: list[_Escolha]


def _frase(registro: RegistroSemana) -> str:
    texto = (registro.texto if registro.resumido else registro.titulo).strip()
    return texto if texto.endswith((".", "!", "?")) else f"{texto}."


class RedatorSemanalGemini:
    """Um parágrafo por área, montado com resumos já checados. Só itens do modo
    "resumo" vão ao LLM (D-010), e o LLM devolve só ids."""

    def __init__(
        self,
        chave: SecretStr,
        cliente: httpx.Client,
        modelo: str = MODELO,
        por_area: int = ITENS_POR_PARAGRAFO,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        self._chave = chave
        self._cliente = cliente
        self._esperar = esperar
        self.modelo = modelo
        self.por_area = por_area
        self.metricas = MetricasResumo(modelo=modelo)

    def redigir(self, por_area: dict[Secao, list[RegistroSemana]]) -> dict[Secao, str]:
        # Defesa extra da D-010: nada que não seja do modo "resumo" entra no pedido.
        por_area = {
            a: [r for r in rs if r.modo == "resumo" and r.texto] for a, rs in por_area.items()
        }
        por_area = {a: rs for a, rs in por_area.items() if rs}
        if not por_area:
            return {}
        try:
            escolhas = self._chamar_com_nova_tentativa(por_area)
        except ErroResumo as erro:
            self._log(0, len(por_area), [str(erro)])
            return {}
        paragrafos: dict[Secao, str] = {}
        motivos: list[str] = []
        for escolha in escolhas:
            try:
                area = Secao(escolha.area)
            except ValueError:
                motivos.append("área inesperada")
                continue
            if area not in por_area or area in paragrafos:
                motivos.append("área inesperada ou repetida")
                continue
            da_area = {r.id: r for r in por_area[area]}
            escolhidos: list[RegistroSemana] = []
            for id_ in escolha.ids:
                registro = da_area.get(id_)
                if registro is None:
                    motivos.append(f"{area.value}: id fora da área")
                elif registro not in escolhidos and len(escolhidos) < self.por_area:
                    escolhidos.append(registro)
            if escolhidos:
                paragrafos[area] = " ".join(_frase(r) for r in escolhidos)
        self._log(len(paragrafos), len(por_area), motivos)
        return paragrafos

    def _log(self, montados: int, areas: int, motivos: list[str]) -> None:
        log.info(
            "semana: %s, %d requisições, %d tokens de entrada, %d de saída, "
            "%d de %d parágrafos montados%s",
            self.metricas.modelo,
            self.metricas.requisicoes,
            self.metricas.tokens_entrada,
            self.metricas.tokens_saida,
            montados,
            areas,
            f"; descartes: {'; '.join(sorted(set(motivos)))}" if motivos else "",
        )

    def _chamar_com_nova_tentativa(
        self, por_area: dict[Secao, list[RegistroSemana]]
    ) -> list[_Escolha]:
        try:
            return self._chamar(por_area)
        except ErroResumo as erro:
            if not erro.temporario:
                raise
            log.warning("semana: nova tentativa 1/1 em %.0f s (%s)", ESPERA_NOVA_TENTATIVA, erro)
            self._esperar(ESPERA_NOVA_TENTATIVA)
        return self._chamar(por_area)

    def _chamar(self, por_area: dict[Secao, list[RegistroSemana]]) -> list[_Escolha]:
        modelo = (
            files("jornal_das_seis.prompts")
            .joinpath(f"{VERSAO_PROMPT_SEMANA}.md")
            .read_text("utf-8")
        )
        dados = [
            {
                "area": a.value,
                "itens": [{"id": r.id, "titulo": r.titulo, "texto": r.texto} for r in rs],
            }
            for a, rs in por_area.items()
        ]
        prompt = modelo.format(por_area=self.por_area, areas=json.dumps(dados, ensure_ascii=False))
        texto = _postar(
            self._cliente, self._chave, self.modelo, prompt, SCHEMA_SEMANA, self.metricas
        )
        try:
            return _RespostaSemana.model_validate_json(texto).escolhas
        except ValueError, ValidationError:
            raise ErroResumo("resposta inválida") from None
