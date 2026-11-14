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
| 3 | **1.000 de novo** (o corte cai sempre no caractere 767?) | igual, com `--tamanho 1000` |
| 4 | 800 caracteres (logo acima do corte observado) | igual, com `--tamanho 800` |
| 5 | **1.000 só ASCII** (revisado em 12/11): o limite de 768 é em caracteres ou em bytes? | `uv run python -m jornal_das_seis enviar-teste --canal whatsapp --tamanho 1000 --sem-acentos --mostrar-resposta` |
| 6 | 2 mensagens curtas com 10 s de intervalo | `enviar-teste --canal whatsapp` duas vezes, marcando 10 s no relógio |
| 7 | 2 mensagens curtas com 60 s de intervalo | igual, com 60 s |

**Revisão de 12/11/2026:** o dia 4 mostrou corte fixo em 768, no meio de uma palavra. No texto com acentos, caracteres (768), bytes (854) e UTF-16 (773) andam juntos. O dia 5 usa um texto só ASCII (1 caractere = 1 byte): se cortar em **768**, o limite é em caracteres; se cortar perto de **854**, é em bytes.

**Revisão de 10/11/2026:** o dia 2 cortou em 767 caracteres, com HTTP 200. Os dias 3 a 5 deixaram de dobrar o tamanho (2.000, 4.000 e 8.000 com certeza cortariam) e passaram a **refinar o ponto de corte** e a checar se ele é fixo.

Cada comando imprime:
- `N caracteres visíveis; texto na URL: M caracteres` (dias 1 a 5);
- `canal whatsapp aceitou a mensagem` ou `envio falhou: whatsapp: HTTP <código>`;
- `início da resposta (redigido): '...'`: anote um resumo, por exemplo "Message queued" ou um texto de erro.

## Achado fora do protocolo (12/11/2026, 09:08): limite de taxa
Na primeira edição real, com intervalo de 10 s, 7 mensagens de até 700 caracteres foram aceitas e entregues inteiras. A **8ª recebeu HTTP 403**. A reserva para o Telegram funcionou. O intervalo passou a 30 s (revisão da D-031). Os dias 6 e 7 continuam valendo para medir o limite.

## Registro
| Data | Tamanho (caracteres) | Texto na URL | HTTP | Chegou? | Truncou? (último marcador) | Corpo da resposta (resumo) | Observação |
|---|---|---|---|---|---|---|---|
| 09/11/2026 17:02 | 500 | 788 | 200 | Sim | Não (chegou `[FIM 500]`) | HTML "Message to: … Text to send: …" (eco do pedido) | A resposta ecoa o telefone, que saiu redigido. Acentos e emojis chegaram certos. |
| 10/11/2026 17:36 | 1000 | 1578 | 200 | Sim, **incompleta** | **Sim**: parou no caractere 767 (853 bytes UTF-8; 1.221 na URL), depois do `[0500]` e sem `[FIM 1000]`; sem "Ler mais" | HTML "Message to: … Text to send: …" com o texto **inteiro** | **HTTP 200 não garante entrega completa**: o CallMeBot aceitou e ecoou tudo, e o WhatsApp recebeu 77%. |
| 11/11/2026 17:32 | 1000 (repetição) | 1578 | não informado (a mensagem chegou) | Sim, **incompleta** | **Sim**, no **mesmo ponto**: caractere 767 (853 bytes; 1.221 na URL), logo antes de " futebol" | não informado | **O corte é determinístico**: mesmo texto, mesmo ponto em dois dias. Cai antes de um espaço, o que sugere limite fixo com corte no fim de uma palavra. |
| 12/11/2026 17:23 | 800 | 1271 | não informado (a mensagem chegou: **o 403 das 09:09 foi temporário**) | Sim, **incompleta** | **Sim**: caractere **768** (854 bytes; 773 UTF-16; 1.222 na URL), **no meio da palavra** ("f\|utebol") | não informado | **O limite é fixo em 768 e não respeita palavras.** Nos dias 2 e 3, o 768º caractere era um espaço, que some no fim da mensagem (por isso pareceu 767). Caracteres, bytes e UTF-16 ainda andam juntos: falta separar qual unidade conta. |
| 13/11/2026 23:11 | 1000 **só ASCII** | 1068 | 200 ("aceitou") | Sim, **incompleta** | **Sim**: 767 visíveis = 767 bytes; o 768º era um espaço, que some no fim (819 na URL) | HTML "Message to: … Text to send: …" | **O limite é de 768 caracteres Unicode, não de bytes** (seria 854), **nem de UTF-16** (no dia 4 o corte foi em 768 caracteres = 773 UTF-16), **nem do tamanho da URL** (819 aqui, 1.222 no dia 4). |
| | | | | | | | |

## Conclusão sobre o tamanho (13/11/2026)
O CallMeBot entrega no máximo **768 caracteres** (pontos de código Unicode, como o `len()` do Python), corta no meio da palavra e mesmo assim responde **HTTP 200**. O limite de 700 da D-023 mede exatamente essa unidade, já conta a numeração `(n/N)` e deixa 68 caracteres de folga.

## Conclusão sobre a taxa (13/11/2026)
- 403 depois de 7 mensagens seguidas (12/11, 10 s de intervalo) e depois de 7 em ~6 min (13/11, 30 s de intervalo, contando um teste anterior).
- Uma mensagem **1,5 min depois** do 403 foi aceita: o bloqueio é **curto**.
- Os dias 6 e 7 (2 mensagens) mediriam menos que as edições reais e foram substituídos pela regra de reenvio (D-033), que as próximas edições validam.
