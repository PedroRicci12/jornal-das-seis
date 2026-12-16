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
from jornal_das_seis.modelos import Item, Resumo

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


def _sem_resumo(item: Item) -> Resumo:
    return Resumo(item_id=item.id, texto=item.trecho, com_resumo=False)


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
        resumiveis = [i for i in itens if i.modo == "resumo" and i.trecho]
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
                resumos.append(_sem_resumo(item))
                if item in resumiveis:
                    self.metricas.sem_resumo += 1
                continue
            self.metricas.resumidos += 1
            resumos.append(Resumo(item_id=item.id, texto=texto, com_resumo=True))
        log.info(
            "resumo: %s, %d requisições, %d tokens de entrada, %d de saída, "
            "%d resumidos, %d sem resumo%s",
            self.metricas.modelo,
            self.metricas.requisicoes,
            self.metricas.tokens_entrada,
            self.metricas.tokens_saida,
            self.metricas.resumidos,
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
            if item_resposta.resumo is None:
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


# --- D-046: destaques da semana (domingo) ------------------------------------------

VERSAO_PROMPT_SEMANA = "semana_v1"
DESTAQUES_POR_SECAO = 3
SCHEMA_SEMANA = {
    "type": "object",
    "properties": {"ids": {"type": "array", "items": {"type": "string"}}},
    "required": ["ids"],
}


class _RespostaSemana(BaseModel):
    ids: list[str]


class SeletorSemanalGemini:
    """O Gemini só ESCOLHE ids entre os títulos da semana; o texto mostrado vem
    sempre do registro guardado, nunca do modelo."""

    def __init__(
        self,
        chave: SecretStr,
        cliente: httpx.Client,
        modelo: str = MODELO,
        por_secao: int = DESTAQUES_POR_SECAO,
        esperar: Callable[[float], None] = time.sleep,
    ) -> None:
        self._chave = chave
        self._cliente = cliente
        self._esperar = esperar
        self.modelo = modelo
        self.por_secao = por_secao
        self.metricas = MetricasResumo(modelo=modelo)

    def escolher(self, registros: list[RegistroSemana]) -> list[RegistroSemana] | None:
        """Até `por_secao` por seção, na ordem guardada. None = indisponível."""
        if not registros:
            return []
        try:
            ids = self._chamar_com_nova_tentativa(registros)
        except ErroResumo as erro:
            log.info("semana: destaques indisponíveis (%s)", erro)
            return None
        por_id = {r.id: r for r in registros}
        contagem: dict[str, int] = {}
        escolhidos: set[str] = set()
        for id_ in ids:
            registro = por_id.get(id_)
            if registro is None or id_ in escolhidos:
                continue
            if contagem.get(registro.secao, 0) >= self.por_secao:
                continue
            contagem[registro.secao] = contagem.get(registro.secao, 0) + 1
            escolhidos.add(id_)
        resultado = [r for r in registros if r.id in escolhidos]
        log.info(
            "semana: %s, %d requisições, %d tokens de entrada, %d de saída, %d destaques de %d",
            self.metricas.modelo,
            self.metricas.requisicoes,
            self.metricas.tokens_entrada,
            self.metricas.tokens_saida,
            len(resultado),
            len(registros),
        )
        return resultado

    def _chamar_com_nova_tentativa(self, registros: list[RegistroSemana]) -> list[str]:
        try:
            return self._chamar(registros)
        except ErroResumo as erro:
            if not erro.temporario:
                raise
            log.warning("semana: nova tentativa 1/1 em %.0f s (%s)", ESPERA_NOVA_TENTATIVA, erro)
            self._esperar(ESPERA_NOVA_TENTATIVA)
        return self._chamar(registros)

    def _chamar(self, registros: list[RegistroSemana]) -> list[str]:
        modelo = (
            files("jornal_das_seis.prompts")
            .joinpath(f"{VERSAO_PROMPT_SEMANA}.md")
            .read_text("utf-8")
        )
        dados = [{"id": r.id, "secao": r.secao.value, "titulo": r.titulo} for r in registros]
        prompt = modelo.format(
            por_secao=self.por_secao, itens=json.dumps(dados, ensure_ascii=False)
        )
        texto = _postar(
            self._cliente, self._chave, self.modelo, prompt, SCHEMA_SEMANA, self.metricas
        )
        try:
            return _RespostaSemana.model_validate_json(texto).ids
        except ValueError, ValidationError:
            raise ErroResumo("resposta inválida") from None
