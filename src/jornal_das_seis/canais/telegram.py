"""Telegram Bot API (gratuita). Canal de reserva.

Atenção: o token vai no caminho da URL (/bot<token>/...). Mesmo cuidado do
CallMeBot: nenhuma exceção do httpx sai daqui.
"""

import httpx
from pydantic import SecretStr

from jornal_das_seis.canais.base import TIMEOUT_ENVIO, ErroDeEnvio, ResultadoEnvio

URL_BASE = "https://api.telegram.org"
# sendMessage: "1-4096 characters after entities parsing" (documentação oficial)
LIMITE_TELEGRAM = 4096


class CanalTelegram:
    nome = "telegram"
    limite_caracteres = LIMITE_TELEGRAM

    def __init__(self, token: SecretStr, chat_id: SecretStr, cliente: httpx.Client) -> None:
        self._token = token
        self._chat_id = chat_id
        self._cliente = cliente

    def enviar(self, texto: str) -> ResultadoEnvio:
        url = f"{URL_BASE}/bot{self._token.get_secret_value()}/sendMessage"
        corpo = {
            "chat_id": self._chat_id.get_secret_value(),
            "text": texto,
            "parse_mode": "HTML",  # D-032: o texto chega já convertido por para_html
        }
        try:
            resposta = self._cliente.post(url, json=corpo, timeout=TIMEOUT_ENVIO)
        except httpx.HTTPError as erro:
            raise ErroDeEnvio(f"telegram: falha de rede ({type(erro).__name__})") from None

        try:
            dados = resposta.json()
        except ValueError:
            dados = {}
        if resposta.status_code != 200 or not dados.get("ok"):
            # "description" é o texto de erro do Telegram (ex.: "chat not found");
            # não contém o token. Truncado por garantia.
            descricao = str(dados.get("description", "sem descrição"))[:200]
            raise ErroDeEnvio(f"telegram: HTTP {resposta.status_code}: {descricao}")
        return ResultadoEnvio(canal=self.nome)
