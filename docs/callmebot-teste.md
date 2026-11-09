# Teste de uma semana do CallMeBot

A página oficial do CallMeBot não declara **limite de taxa nem tamanho máximo de mensagem**. Este teste mede os dois antes de definirmos como dividir a edição (Etapa 7).

## Regras
- No máximo 2 envios por dia, sempre para o seu próprio número (o serviço gratuito é "only for personal use").
- Quem confirma se a mensagem chegou é você, olhando o WhatsApp. HTTP 200 só quer dizer que o serviço aceitou o pedido.
- Nada de telefone ou chave nesta tabela.

## Hipótese a separar
O texto vai na URL (GET). Uma mensagem longa pode falhar por limite de tamanho de URL (HTTP 414 ou erro de rede) antes de chegar ao limite do WhatsApp. A coluna "Resultado" registra qual dos dois aconteceu.

## Plano
| Dia | Teste |
|---|---|
| 1 | 500 caracteres |
| 2 | 1.000 caracteres |
| 3 | 2.000 caracteres |
| 4 | 4.000 caracteres |
| 5 | 8.000 caracteres (ou o último tamanho que funcionou × 1,5, se o dia 4 falhar) |
| 6 | 2 mensagens curtas com 10 s de intervalo |
| 7 | 2 mensagens curtas com 60 s de intervalo |

## Registro
| Data | Tamanho (caracteres) | HTTP | Chegou? | Truncou? | Resultado / observação |
|---|---|---|---|---|---|
| | | | | | |
