"""Configuração lida de variáveis de ambiente (Actions) ou do .env local.

Todo valor sensível é SecretStr: aparece como '**********' em repr, str e logs.
Telefone e chat_id também são segredos aqui (são dados pessoais).
"""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    callmebot_phone: SecretStr | None = None
    callmebot_apikey: SecretStr | None = None
    telegram_bot_token: SecretStr | None = None
    telegram_chat_id: SecretStr | None = None
    football_data_token: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    # E-mail (D-030): dado pessoal, tratado como segredo
    email_remetente: SecretStr | None = None
    email_senha_app: SecretStr | None = None
    email_destino: SecretStr | None = None

    def segredos(self) -> list[str]:
        """Valores de todos os segredos preenchidos, para o Redator de logs."""
        valores = []
        for campo in type(self).model_fields:
            valor = getattr(self, campo)
            if isinstance(valor, SecretStr) and valor.get_secret_value():
                valores.append(valor.get_secret_value())
        return valores
