"""WhatsApp pelo CallMeBot (gratuito, uso pessoal, só para o próprio número).

Atenção: telefone e chave vão na query string. Por isso nenhuma exceção do
httpx (que carrega a URL) pode sair daqui, e a URL nunca é registrada em log.
"""

import re

import httpx
from pydantic import SecretStr

from jornal_das_seis.canais.base import TIMEOUT_ENVIO, ErroDeEnvio, ResultadoEnvio
from jornal_das_seis.montagem import LIMITE_MENSAGEM

URL = "https://api.callmebot.com/whatsapp.php"
TAMANHO_DETALHE = 300
# D-038 (18/11): o corpo do 210 diz que a mensagem foi "added into the queue":
# até 16 mensagens a cada 240 min saem na hora; acima disso, ficam na fila e
# saem agrupadas depois. É aceitação, não recusa.
STATUS_NA_FILA = 210

# D-036 (sondas de 18/11): o servidor do CallMeBot recusa com HTTP 403 qualquer
# texto com "$" seguido de "(" (ex.: "R$ (17)"; parece "$(" de shell). O
# travessão quebra o padrão sem mudar o sentido: "R$ (17)" -> "R$ – (17)".
_PADRAO_BARRADO = re.compile(r"\$\s*([({])")
# Sonda 11 (18/11): o CallMeBot APAGA o apóstrofo e as aspas retos ("Nvidia's"
# chegou "Nvidias"), mas mantém os tipográficos. Trocamos antes de enviar.
_ASPAS_EM_PAR = re.compile(r'"([^"\n]*)"')
# Links ficam intactos: trocar um caractere dentro da URL quebraria o link.
_LINK = re.compile(r"(https?://\S+)")
# D-038 (sondas de 18/11, que chegaram em 19/11): "D’Or (x)" e "D’Or – (x)" levam
# 403, mas "D’Or [x]", "D’Or, que (x)", "D’Ar (x)" e "Or (x)" passam. Hipótese:
# o filtro lê "’Or (" como "'or (" de injeção de SQL. Os parênteses viram
# colchetes (forma testada). "and" não foi testado: protegido por precaução.
_APOSTROFO_OR = re.compile(r"’(or|and)(\s*[–-]?\s*)\(([^()\n]*)\)", re.IGNORECASE)
# D-043 (25/11): com o contador zerado, o CallMeBot responde HTTP 200 mas não
# envia; o corpo termina em "<b>Message not sent</b>" (sonda de 25/11). O aviso
# "You have 0 messages left" sozinho não basta: a última mensagem da cota chega
# com ele.
_NAO_ENVIADA = re.compile(r"message\s+not\s+sent", re.IGNORECASE)


def _proteger_trecho(trecho: str) -> str:
    trecho = _PADRAO_BARRADO.sub(r"$ – \1", trecho)
    trecho = trecho.replace("'", "’")
    trecho = _APOSTROFO_OR.sub(r"’\1\2[\3]", trecho)
    trecho = _ASPAS_EM_PAR.sub(r"“\1”", trecho)
    return trecho.replace('"', "”")  # aspa sozinha (ex.: 5" de polegada)


def proteger_padroes_barrados(texto: str) -> str:
    """Só o WhatsApp precisa disto: Telegram e e-mail recebem o texto original."""
    partes = _LINK.split(texto)  # índices ímpares = links
    return "".join(p if k % 2 else _proteger_trecho(p) for k, p in enumerate(partes))


class CanalCallMeBot:
    nome = "whatsapp"
    limite_caracteres = LIMITE_MENSAGEM  # D-023: corte observado em 767

    def __init__(self, telefone: SecretStr, apikey: SecretStr, cliente: httpx.Client) -> None:
        self._telefone = telefone
        self._apikey = apikey
        self._cliente = cliente

    def enviar(self, texto: str) -> ResultadoEnvio:
        params = {
            "phone": self._telefone.get_secret_value(),
            "text": proteger_padroes_barrados(texto),
            "apikey": self._apikey.get_secret_value(),
        }
        try:
            resposta = self._cliente.get(URL, params=params, timeout=TIMEOUT_ENVIO)
        except httpx.HTTPError as erro:
            # "from None" corta o encadeamento: o traceback não mostra o erro
            # original do httpx, cuja mensagem pode conter a URL com a chave.
            raise ErroDeEnvio(f"whatsapp: falha de rede ({type(erro).__name__})") from None

        if resposta.status_code not in (200, STATUS_NA_FILA):
            # O corpo NÃO entra na mensagem (o CallMeBot ecoa o telefone).
            # Fica em `detalhe` só para diagnóstico redigido (o 403 de 12/11).
            raise ErroDeEnvio(
                f"whatsapp: HTTP {resposta.status_code}",
                detalhe=resposta.text[:TAMANHO_DETALHE],
                status=resposta.status_code,
            )
        if _NAO_ENVIADA.search(resposta.text):
            # Sem status: não é conteúdo barrado (403), então a entrega para o
            # WhatsApp e leva a edição completa ao Telegram, com aviso.
            raise ErroDeEnvio(
                "whatsapp: sem cota no CallMeBot (mensagem não enviada)",
                detalhe=resposta.text[:TAMANHO_DETALHE],
            )
        # Guardado (não registrado) para diagnóstico.
        return ResultadoEnvio(
            canal=self.nome,
            detalhe=resposta.text[:TAMANHO_DETALHE],
            na_fila=resposta.status_code == STATUS_NA_FILA,
        )
