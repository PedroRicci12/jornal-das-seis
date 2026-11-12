"""E-mail pelo Gmail SMTP com senha de app (D-030). Segunda reserva.

A senha de app exige a verificação em duas etapas na conta Google
(support.google.com/mail/answer/185833). Remetente, destino e senha são
SecretStr: o e-mail do dono é dado pessoal. Mensagens de erro de servidores
SMTP podem trazer o endereço, então só o TIPO do erro sai daqui.
"""

import smtplib
from collections.abc import Callable
from email.message import EmailMessage

from pydantic import SecretStr

from jornal_das_seis.canais.base import TIMEOUT_ENVIO, ErroDeEnvio, ResultadoEnvio

HOST = "smtp.gmail.com"
PORTA = 465  # SMTP com SSL desde o início


class CanalEmail:
    nome = "email"
    limite_caracteres = None  # a edição inteira numa mensagem

    def __init__(
        self,
        remetente: SecretStr,
        senha_app: SecretStr,
        destino: SecretStr,
        fabrica_smtp: Callable[..., smtplib.SMTP_SSL] = smtplib.SMTP_SSL,
        assunto: str = "Jornal das Seis",
    ) -> None:
        self._remetente = remetente
        self._senha = senha_app
        self._destino = destino
        self._fabrica = fabrica_smtp
        self.assunto = assunto

    def enviar(self, texto: str) -> ResultadoEnvio:
        mensagem = EmailMessage()
        mensagem["From"] = self._remetente.get_secret_value()
        mensagem["To"] = self._destino.get_secret_value()
        mensagem["Subject"] = self.assunto
        mensagem.set_content(texto)
        try:
            with self._fabrica(HOST, PORTA, timeout=TIMEOUT_ENVIO) as smtp:
                smtp.login(self._remetente.get_secret_value(), self._senha.get_secret_value())
                smtp.send_message(mensagem)
        except (smtplib.SMTPException, OSError) as erro:
            raise ErroDeEnvio(f"email: falha ({type(erro).__name__})") from None
        return ResultadoEnvio(canal=self.nome)
