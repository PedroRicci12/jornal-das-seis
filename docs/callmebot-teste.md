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

## Edição de 14/11/2026: o reenvio de 2 min não bastou
**Fatos** (log do envio + horários de chegada informados pelo dono):
- 9 partes com 30 s de intervalo, começando às 07:59:18. As partes 1 a 6 foram aceitas.
- A parte 7/9 levou HTTP 403. Os dois reenvios da D-033 (2 min e 4 min depois) também levaram 403. A edição inteira foi pelo Telegram às 08:06:27, com o aviso, em 2 mensagens (444 s no total). O estado foi gravado.
- O reenvio foi deduzido pelos horários (180 s de intervalos + 240 s de esperas ≈ 444 s), porque o log ainda não registrava cada tentativa. A partir desta data, ele registra cada parte aceita e cada reenvio.
- **Chegada no WhatsApp:** a 1/9 às 07:59, a 2/9 às 08:00 e as **partes 3 a 6 juntas numa mensagem só, às 08:05**, separadas por uma linha de sublinhados. Mesmo somando mais de 768 caracteres, chegaram inteiras.

**Leitura:**
- Fato: o bloqueio durou **mais de 4 min**, e não os ~1,5 min sugeridos em 13/11.
- Fato: o CallMeBot **guarda as mensagens numa fila** e entrega mais devagar do que recebe, juntando as que acumulam.
- Hipótese: o 403 aparece quando essa fila enche, o que explicaria o bloqueio sempre por volta da 7ª mensagem, com 10 s ou com 30 s. O 403 do reenvio das ~08:06, depois de a fila ter sido entregue às 08:05, indica que pode haver também um castigo de alguns minutos. Três episódios não bastam para decidir.

**Próximo teste (15/11):** envio espaçado, com 5 min entre as partes (`enviar --confirmar --intervalo-whatsapp 300`, ~35 a 40 min), para não encher a fila. Se nenhuma parte levar 403, o envio espaçado vira a base do horário da Etapa 8. Se levar, a alternativa é mandar só as manchetes no WhatsApp.

## Edição de 15/11/2026: o espaçamento de 5 min não evitou o 403
**Fatos** (log com cada parte + horários de chegada informados pelo dono):
- 6 partes com 5 min de intervalo. Aceitas às 08:00:37, 08:05:37, 08:10:38 e 08:15:39 (partes 1 a 4).
- A parte 5/6 levou HTTP 403 às 08:20:39 e de novo nos reenvios (08:22:40 e 08:24:42). A edição inteira foi pelo Telegram às 08:24, em 1 mensagem com o aviso. O estado foi gravado (1.472 s no total).
- **Chegada no WhatsApp:** as partes 1 e 2 juntas numa mensagem às 08:06 (a 1 tinha sido aceita às 08:00), a 3 às 08:11 e a 4 às 08:15.

| Data | Intervalo | Aceitas antes do 403 |
|---|---|---|
| 12/11 | 10 s | 7 |
| 13/11 | 30 s | 6 (+1 teste) |
| 14/11 | 30 s | 6 |
| 15/11 | 5 min | 4 |

**Leitura:**
- Fato: espaçar **não evitou** o 403. A hipótese da fila cheia (14/11) caiu.
- Fato: o número de mensagens aceitas não acompanha o intervalo e vem caindo.
- Hipótese: um limite por **quantidade** (por hora, por dia, ou um castigo que endurece a cada 403). Os dados não decidem entre elas.
- **Lacuna:** o corpo da resposta 403 nunca foi lido. A partir de 16/11, `enviar --diagnostico ARQ` grava esse corpo, redigido, num arquivo local (nunca no log, que é público no Actions, porque o corpo ecoa o telefone).

**Próximo teste (16/11):** 10 min entre as partes, com o corpo do 403 gravado (`enviar --confirmar --intervalo-whatsapp 600 --diagnostico ARQ`, ~50 min). Se o 403 vier de novo por volta da 4ª ou 5ª parte, o intervalo não importa.

## Edição de 16/11/2026: 10 min de intervalo, 7 aceitas e o corpo do 403
**Fatos** (log + arquivo de diagnóstico + horários informados pelo dono):
- 10 partes com 10 min de intervalo (o Gemini falhou e os 10 itens elegíveis saíram sem resumo, o que aumentou a edição). As partes 1 a 7 foram aceitas das 10:44:41 às 11:44:46.
- A parte 8/10 levou HTTP 403 às 11:54:47 e nos 2 reenvios. A edição inteira foi pelo Telegram às 11:58:51, em 2 mensagens. O estado foi gravado (4.462 s no total).
- **Chegada no WhatsApp:** cada parte chegou no minuto em que foi aceita (10:44, 10:54, 11:04, 11:14, 11:24, 11:36 e 11:45), e nenhuma veio junto com outra.
- **Corpo do 403** (gravado com `--diagnostico`, redigido): a página padrão "403 Forbidden — You don't have permission to access this resource" do Apache em `cmb-app.callmebot.com`, igual nas 3 tentativas. **Não há motivo nem limite escrito.**

| Data | Intervalo | Aceitas antes do 403 |
|---|---|---|
| 12/11 | 10 s | 7 |
| 13/11 | 30 s | 6 (+1 teste) |
| 14/11 | 30 s | 6 |
| 15/11 | 5 min | 4 |
| 16/11 | 10 min | 7 |

## Conclusão sobre a quantidade de mensagens (16/11/2026)
- Em 5 edições reais, o CallMeBot recusou com 403 depois de **4 a 7 mensagens**, com qualquer intervalo de 10 s a 10 min. Nenhuma edição com mais de 4 partes chegou inteira.
- Hipótese (não confirmada): uma regra de bloqueio no servidor web, antes da aplicação do CallMeBot. Por isso o 403 não diz o motivo.
- **Decisão (D-035):** o WhatsApp recebe uma edição compacta de até 3 partes, abaixo do menor número observado (4), e o Telegram recebe sempre a edição completa.

## Edição de 17/11/2026: compacta (D-035), 2 aceitas
**Fatos** (log + diagnóstico + horários informados pelo dono):
- A compacta tinha 3 partes, com 30 s entre elas. As partes 1/3 e 2/3 foram aceitas às 09:18:58 e às 09:19:30 e chegaram às 09:19.
- A parte 3/3 levou HTTP 403 às 09:20:01 e nos 2 reenvios. O corpo era a mesma página genérica do Apache.
- A edição completa chegou pelo Telegram às 09:24, em 2 mensagens com aviso. O estado foi gravado.
- Hipótese da época: uma cota de ~9 mensagens em 24 h. Ela caiu no dia seguinte.

## Edição de 18/11/2026: 1 aceita, e as sondas acham a causa
**Fatos da edição:**
- Começou às 09:30, mais de 24 h depois da última mensagem aceita.
- A 1/3 foi aceita às 09:30:20 e chegou às 09:32.
- A 2/3 levou 403 às 09:30:51 e nos 2 reenvios.
- No Telegram, a 1/2 chegou às 09:34, e a 2/2 falhou por erro de rede (`ReadError`). A edição completa chegou por e-mail às 09:34.

**Sondas** (mensagens curtas enviadas uma a uma às 09:44 e 09:45, logo depois da edição):
- A parte 2/3 foi remontada sem rede a partir do conteúdo recebido. A 1/3 remontada saiu idêntica à que chegou, então a 2/3 remontada é a mesma que foi recusada.

| Sonda | Conteúdo | Resultado |
|---|---|---|
| 1 | Texto simples (controle) | aceita |
| 2 | `Selic meta: 13,75 % a.a. (18/11/2026)` | aceita |
| 3 | Bloco inteiro dos indicadores | **403** |
| 4 | O resto da parte 2/3 (Estado de SP + Cidades) | aceita |
| 5 | `Dólar comercial (venda): 5,79 R$ (17/11/2026)` | **403** |
| 6 | A mesma linha com "reais" no lugar de "R$" | aceita |
| 7 | `R$ 5,79` | aceita |
| 8 | `R$ (17)` | **403** |
| 9 | `Dólar comercial (venda): R$ 5,79 (17/11/2026)` | aceita |

## Conclusão definitiva sobre o 403 (18/11/2026)
- **Causa:** o servidor do CallMeBot recusa com 403 qualquer texto com `R$ (`, ou seja, `$` seguido de `(`. Esse trecho estava na linha do dólar dos indicadores, presente em **toda** edição.
- A página genérica do Apache é o padrão de um filtro de segurança no servidor. A explicação mais provável é que `$ (` se parece com `$(`, que executa um comando no shell. O filtro em si não aparece; o que se vê é só o efeito.
- **Isso explica todos os dados de 12 a 18/11:**
  - o 403 caía na parte que trazia a Economia: da 5ª à 8ª parte na edição completa, a 3/3 e a 2/3 na compacta;
  - o reenvio nunca funcionou, porque repetia o mesmo texto;
  - uma mensagem diferente passava logo depois de um 403 (13/11 e as sondas de 18/11).
- **Hipóteses que caíram:** limite de taxa, fila cheia, castigo crescente e cota de 24 h.
- **Lição:** um erro sem motivo pede um experimento que isole a variável (bissecção do conteúdo), não mais suposições sobre o tempo. O sinal estava nos dados desde 13/11: um texto diferente passava na hora, e o mesmo texto nunca passava.
- **Decisão (D-036):**
  - o dólar sai como `R$ 5,79`;
  - o canal do WhatsApp neutraliza `$ (` e `${`;
  - um 403 pula só a parte barrada;
  - o WhatsApp volta a receber a edição completa.

## Edição de 18/11/2026 às 10:28: edição completa inteira no WhatsApp (D-036)
**Fatos** (log + horários informados pelo dono):
- Primeiro, 1 sonda com o texto protegido (`R$ – (17)`), aceita às 10:28:09.
- Depois, a edição completa com 8 partes de até 700 caracteres e 30 s entre elas. **As 8 foram aceitas** das 10:28:33 às 10:32:29, sem nenhum 403. O Telegram e o e-mail não foram acionados, e o envio levou 250 s.
- **Chegada:** 6 mensagens no WhatsApp, das 10:28 às 10:33. O CallMeBot juntou algumas mensagens da fila, separadas por uma linha `*____*` (a sonda com a 1/8, a 5/8 com a 6/8 e a 7/8 com a 8/8). Nada se perdeu, e a numeração `(n/8)` mantém a ordem.
- A linha do dólar chegou como `Dólar comercial (venda): R$ 5,79 (17/11/2026)`.

## Sonda 11 (18/11/2026): apóstrofo e aspas
- **Defeito observado na edição das 10:28:** dois títulos chegaram como "Nvidias revenue…" e "Googles AI answers…". A coleta mostrou que a fonte e o nosso código mantêm o apóstrofo (`Nvidia's`, `Google's`).

| Parte | Enviado | Chegou |
|---|---|---|
| A | `Nvidia's` (apóstrofo reto) | `Nvidias` |
| B | `Nvidia’s` (apóstrofo tipográfico) | `Nvidia’s` |
| C | `"x"` (aspas retas) | `x` |

- **Conclusão:** o CallMeBot **apaga** `'` e `"` retos, sem recusar a mensagem, e mantém os tipográficos. O canal do WhatsApp passa a trocar `'` por `’` e `"x"` por `“x”`. Os links não mudam, e Telegram e e-mail recebem o texto original.

## Primeiro disparo do workflow (18/11/2026, 14:52) e sondas das 16:35
**Fatos da edição** (log do Actions + horários informados pelo dono):
- Foram 9 partes. As partes 1 a 7 e a 9 foram aceitas. A **8/9 levou 403** e foi pulada (D-036).
- O Telegram recebeu a edição completa com o aviso, às 14:57.
- O WhatsApp entregou tudo em 3 mensagens, entre 14:55 e 14:57, porque o CallMeBot agrupou as partes.

**Sondas** (enviadas uma a uma, com a mesma proteção do canal):

| Sonda | Texto | Resultado |
|---|---|---|
| A | Parte 8/9 remontada a partir do texto recebido | **403** (a remontagem confere) |
| B1 / B3 | Notícias "desempregados" / BBC | aceitas |
| B2 | Notícia "Rede D’Or (RDOR3) sobe…" | **403** |
| C1 | `Rede D’Or (RDOR3) sobe após anunciar a venda` | **403** |
| C2 | Só o link | aceita |
| C3 | `Rede D’Or RDOR3 sobe` (sem parênteses) | aceita |
| C4 / C5 | `ouro (RDOR3)` / `maior (teste)` | aceitas |
| D1 / D2 | `or (x)` / `Or (x)` | aceitas |
| D3 | `D’Or (x)` | **403** |
| D4 | `and (x)` | aceita |
| D5 | `gold or silver` | **HTTP 210** |
| D6 | `D’Or – (x)` | **403** |
| E1–E5, F1 | Variações e um texto simples | **HTTP 210** (todas) |

- **Conclusão 1:** um apóstrofo seguido de "Or" e de um parêntese é barrado com 403, e o travessão não resolve. Sem o apóstrofo ou sem o parêntese, a mensagem passa.
  - **Hipótese (não confirmada):** o filtro converte `’` em `'` e enxerga `'Or (`, um padrão de injeção de SQL.
  - As sondas E, que separariam "qualquer palavra" de "só or/and", caíram na fila e não valem como teste.
- **Conclusão 2 (fato):** o HTTP 210 é **aceitação na fila**, não recusa. O corpo da resposta diz, em inglês: *"The messages was added into the queue. Up to 16 messages per 240 minutes, the messages will be sent inmediatelly."*
  - Acima desse limite, as mensagens ficam na fila e são agrupadas.
  - Naquele momento, já tinham sido enviadas ~27 mensagens em menos de 4 h: 9 da edição e ~18 sondas.
  - É o primeiro limite de quantidade **declarado** pelo próprio serviço. Ele não explica os 403 de 12 a 18/11.

## As sondas da fila chegaram (19/11/2026, 09:53)
- As 7 sondas que tinham voltado com HTTP 210 em 18/11, entre 16:37 e 16:38 (D5, E1 a E5 e F1), **chegaram todas em 19/11, às 09:53**, agrupadas na mesma mensagem da parte 1/9 da edição disparada às 09:52.
- **Fato:** com 210, a mensagem ficou ~17 h na fila e só saiu no envio seguinte. É um caso só, então não sabemos se sempre funciona assim.
- **Conteúdo:** o 210 vem da aplicação do CallMeBot, depois que a mensagem já passou pelo filtro. Por isso, essas sondas também valem como teste de conteúdo. Todas passaram:

| Sonda | Texto | Resultado no filtro |
|---|---|---|
| E1 | `D’Ar (x)` | passou |
| E2 | `O’Neil or (x)` | passou |
| E3 | `D’Or [x]` | passou |
| E5 | `D’Or, que (x)` | passou |

- **Conclusão:** só é barrado o apóstrofo seguido de "Or" e de `(`, com no máximo espaço ou travessão entre eles (D3 e D6, com 403). Os colchetes passam, e essa vira a troca no canal (D-038).

## Contador "messages left" (23/11/2026)
- **Fato:** na edição de 23/11, o CallMeBot acrescentou a cada parte, além do aviso "I need your support" (que aparece desde 21/11), a linha "You have N messages left". O contador caiu de 20 para 13 ao longo das 10 partes. Ele não aparecia nas partes 1 e 2, que chegaram juntas na mesma mensagem.
- **Documentação oficial** (lida em 23/11):
  - o artigo da API do WhatsApp diz só "The Free API is only for personal use";
  - nenhuma página lida fala de cota de mensagens, explica o contador ou diz o que acontece quando ele chega a 0.
- **A verificar em 24/11:** se o contador começar de novo perto de 22, a cota é diária e as ~10 partes da edição cabem nela. Se continuar caindo a partir de 13, é um total, e precisamos de outra solução.
- **Resultado de 24/11: é um total.** O contador começou em 12 (ontem terminou em 13) e caiu 1 por parte até 1, ao fim das 12 partes. Não voltou a encher de um dia para o outro. Lidas de novo em 24/11, a página da API e a página inicial do CallMeBot continuam sem falar de limite; a página inicial diz que o serviço é um projeto pessoal mantido por doações (doar quebraria a regra de custo zero). Próximo passo do dono: perguntar ao autor (@callmebot_com, contato indicado na página da API) se o contador volta a encher.
- **Ainda não sabemos** o que o CallMeBot responde quando o contador chega a 0. Se vier erro HTTP, o código já leva a edição completa ao Telegram. Se vier 200 sem entregar, a falha seria silenciosa: a conferir em 25/11.
- **O que aconteceu ao chegar a 0 (25/11):** o CallMeBot respondeu HTTP 200 às 13 partes e só a parte 1 chegou (com "You have 0 messages left"). Nenhuma reserva foi acionada.
- **Sonda de 25/11** (1 mensagem, rodada pelo dono; corpo redigido): HTTP 200, "You have 0 messages left", "I need your support. Please, subscribe here to continue using CallMeBot" e, no fim, "**Message not sent**". Essa frase passou a ser o sinal de falta de cota (D-043).
- O link e o número que vêm no aviso não entram em nenhum arquivo.
