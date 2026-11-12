"""Canal de e-mail (Gmail SMTP com senha de app, D-030) com SMTP falso."""

import smtplib

import pytest
from pydantic import SecretStr

from jornal_das_seis.canais.base import Canal, ErroDeEnvio
from jornal_das_seis.canais.email import CanalEmail

REMETENTE = "remetente.ficticio@example.com"
DESTINO = "destino.ficticio@example.com"
SENHA = "abcd efgh ijkl mnop"


class SMTPFalso:
    instancias: list[SMTPFalso] = []

    def __init__(self, host, porta, timeout=None, erro=None):
        self.host, self.porta, self.timeout = host, porta, timeout
        self.login_feito = None
        self.enviadas = []
        self.erro = erro
        SMTPFalso.instancias.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def login(self, usuario, senha):
        if self.erro:
            raise self.erro
        self.login_feito = (usuario, senha)

    def send_message(self, mensagem):
        self.enviadas.append(mensagem)


def _canal(erro=None):
    SMTPFalso.instancias = []
    return CanalEmail(
        SecretStr(REMETENTE),
        SecretStr(SENHA),
        SecretStr(DESTINO),
        fabrica_smtp=lambda h, p, timeout: SMTPFalso(h, p, timeout, erro),
        assunto="Jornal das Seis · 12/11/2026 (reserva)",
    )


def test_envia_pelo_gmail_com_ssl_assunto_e_destino():
    canal = _canal()
    resultado = canal.enviar("Edição completa aqui.\nhttps://x.example/1")

    [smtp] = SMTPFalso.instancias
    assert (smtp.host, smtp.porta) == ("smtp.gmail.com", 465)
    assert smtp.login_feito == (REMETENTE, SENHA)
    [msg] = smtp.enviadas
    assert msg["From"] == REMETENTE and msg["To"] == DESTINO
    assert msg["Subject"] == "Jornal das Seis · 12/11/2026 (reserva)"
    assert "https://x.example/1" in msg.get_content()
    assert resultado.canal == "email"


def test_e_um_canal_de_mensagem_unica():
    canal = _canal()
    assert isinstance(canal, Canal)
    assert canal.limite_caracteres is None


@pytest.mark.parametrize(
    "erro",
    [
        smtplib.SMTPAuthenticationError(535, f"5.7.8 Username {REMETENTE} not accepted".encode()),
        OSError("rede fora"),
    ],
)
def test_erro_vira_erro_de_envio_sem_endereco_nem_senha(erro):
    with pytest.raises(ErroDeEnvio) as exc:
        _canal(erro).enviar("x")
    texto = str(exc.value)
    assert REMETENTE not in texto and SENHA not in texto and DESTINO not in texto
    assert exc.value.__cause__ is None and exc.value.__suppress_context__


def test_enviar_teste_aceita_canal_email_e_exige_configuracao(monkeypatch):
    import httpx

    from jornal_das_seis.__main__ import _criar_canal
    from jornal_das_seis.config import Config

    with httpx.Client() as cliente:
        with pytest.raises(SystemExit, match="EMAIL_"):
            _criar_canal("email", Config(_env_file=None), cliente)
        completo = Config(
            _env_file=None,
            email_remetente=SecretStr(REMETENTE),
            email_senha_app=SecretStr(SENHA),
            email_destino=SecretStr(DESTINO),
        )
        canal = _criar_canal("email", completo, cliente)
    assert canal.nome == "email" and "teste" in canal.assunto.lower()
