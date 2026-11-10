# Teste de uma semana do CallMeBot

A página oficial do CallMeBot não declara **limite de taxa nem tamanho máximo de mensagem**. Este teste mede os dois antes de definirmos como dividir a edição (Etapa 7). Ele também responde uma terceira pergunta: o CallMeBot devolve HTTP 200 mesmo quando algo dá errado? Isso define quando cair para o Telegram.

## Regras
- No máximo 2 envios por dia, sempre para o seu próprio número (o serviço gratuito é "only for personal use").
- Quem confirma se a mensagem chegou é você, olhando o WhatsApp. HTTP 200 só quer dizer que o serviço aceitou o pedido.
- Rode os comandos **no seu terminal**. O `--mostrar-resposta` redige o telefone e a chave, mas a resposta é de um serviço de terceiro.
- Nada de telefone ou chave nesta tabela.

## Como ler a mensagem de teste
- Começa com `Teste N caracteres (dd/mm hh:mm).`
- A cada 500 caracteres há um marcador, como `[0500]` e `[1000]`, que termina exatamente naquela posição. Se a mensagem chegou cortada, o último marcador visível diz até onde ela foi.
- Termina com `[FIM N]`. **Se o FIM não apareceu, a mensagem truncou.**
- O texto tem acentos e emojis de propósito, como uma edição real. Na URL, cada letra acentuada ocupa 6 caracteres (`é` → `%C3%A9`) e cada emoji 12. Por isso o comando mostra os dois números: caracteres visíveis e texto na URL.

## Hipótese a separar
O texto vai na URL (GET). Uma mensagem longa pode falhar por limite de tamanho de URL (HTTP 414 ou erro de rede) antes de chegar ao limite do WhatsApp. A coluna "Resultado" registra qual dos dois aconteceu.

## Plano e comandos
| Dia | Teste | Comando |
|---|---|---|
| 1 | 500 caracteres | `uv run python -m jornal_das_seis enviar-teste --canal whatsapp --tamanho 500 --mostrar-resposta` |
| 2 | 1.000 caracteres | igual, com `--tamanho 1000` |
| 3 | 2.000 caracteres | igual, com `--tamanho 2000` |
| 4 | 4.000 caracteres | igual, com `--tamanho 4000` |
| 5 | 8.000 caracteres (ou o último tamanho que funcionou × 1,5, se o dia 4 falhar) | igual, com `--tamanho 8000` |
| 6 | 2 mensagens curtas com 10 s de intervalo | `enviar-teste --canal whatsapp` duas vezes, marcando 10 s no relógio |
| 7 | 2 mensagens curtas com 60 s de intervalo | igual, com 60 s |

Cada comando imprime:
- `N caracteres visíveis; texto na URL: M caracteres` (dias 1 a 5);
- `canal whatsapp aceitou a mensagem` ou `envio falhou: whatsapp: HTTP <código>`;
- `início da resposta (redigido): '...'`: anote um resumo, por exemplo "Message queued" ou um texto de erro.

## Registro
| Data | Tamanho (caracteres) | Texto na URL | HTTP | Chegou? | Truncou? (último marcador) | Corpo da resposta (resumo) | Observação |
|---|---|---|---|---|---|---|---|
| 09/11/2026 17:02 | 500 | 788 | 200 | Sim | Não (chegou `[FIM 500]`) | HTML "Message to: … Text to send: …" (eco do pedido) | A resposta ecoa o telefone, que saiu redigido. Acentos e emojis chegaram certos. |
| 10/11/2026 17:36 | 1000 | 1578 | 200 | Sim, **incompleta** | **Sim**: parou no caractere 767 (853 bytes UTF-8; 1.221 na URL), depois do `[0500]` e sem `[FIM 1000]`; sem "Ler mais" | HTML "Message to: … Text to send: …" com o texto **inteiro** | **HTTP 200 não garante entrega completa**: o CallMeBot aceitou e ecoou tudo, e o WhatsApp recebeu 77%. |
| | | | | | | | |
