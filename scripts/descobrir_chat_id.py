"""Mostra o chat_id das conversas recentes com o seu bot do Telegram.

Uso (rode VOCÊ, no seu terminal; a saída é dado pessoal):
  1. Crie o bot no @BotFather e ponha o token em TELEGRAM_BOT_TOKEN no .env.
  2. No Telegram, mande qualquer mensagem para o bot.
  3. uv run python scripts/descobrir_chat_id.py
  4. Copie o número para TELEGRAM_CHAT_ID no .env.

Imprime só id e tipo do chat (nada de nome ou username).
"""

import sys

import httpx

from jornal_das_seis.config import Config


def main() -> int:
    config = Config()
    if not config.telegram_bot_token:
        print("Falta TELEGRAM_BOT_TOKEN no .env.")
        return 1

    url = f"https://api.telegram.org/bot{config.telegram_bot_token.get_secret_value()}/getUpdates"
    try:
        resposta = httpx.get(url, timeout=30.0)
        dados = resposta.json()
    except (httpx.HTTPError, ValueError) as erro:
        # Só o tipo do erro: a mensagem original do httpx contém a URL com o token.
        print(f"Falha ao consultar o Telegram ({type(erro).__name__}).")
        return 1

    if not dados.get("ok"):
        print(f"Telegram recusou: {dados.get('description', 'sem descrição')}")
        return 1

    chats = {}
    for update in dados.get("result", []):
        mensagem = update.get("message") or update.get("edited_message") or {}
        chat = mensagem.get("chat")
        if chat:
            chats[chat["id"]] = chat.get("type", "?")

    if not chats:
        print("Nenhuma mensagem encontrada. Mande um 'oi' para o bot e rode de novo.")
        return 1
    for chat_id, tipo in chats.items():
        print(f"chat_id={chat_id} (tipo: {tipo})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
