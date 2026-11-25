# Entrega agendada: 14 dias de medição (Etapa 8, D-037)

O workflow `edicao.yml` roda às 05:15, com uma reserva às 05:45, em Brasília. A meta é a edição completa no WhatsApp **até as 06:00**.

## Como medir
- **Atraso de início:** a linha `atraso de início: N min (agendado 05:15, início HH:MM)` no log do passo "Enviar a edição". A conta começa quando o Python inicia, então inclui ~1 min de preparação do job.
- **Hora da entrega:** a linha `entregue às HH:MM (Brasília)` no log.
- **Chegada:** o horário em que a última mensagem chegou no WhatsApp, informado pelo dono.
- **Canal:** WhatsApp, Telegram (reserva) ou e-mail. Também vale anotar partes puladas e se a execução das 05:45 enviou.

## Registro

| Data | Execução | Atraso de início | Entregue (log) | Chegada (WhatsApp) | Canal | Observações |
|---|---|---|---|---|---|---|
| 18/11 | manual (14:52) | — | 14:57 | 14:55 a 14:57 (3 mensagens agrupadas) | WhatsApp 8/9 + Telegram completo | parte 8/9 com 403 por `D’Or (RDOR3)`; estado gravado na branch `estado` |
| 19/11 | 05:15 e 05:45 (agendadas) | — | — | — | — | **não rodaram**: 0 execuções do evento `schedule` com `timezone`; cron trocado para UTC |
| 19/11 | manual (09:52) | — | 09:56 | 09:53 a 09:57 (6 mensagens agrupadas) | WhatsApp 9/9 | sem reserva; links "onde assistir" abriram; as 7 sondas que estavam na fila (210) de 18/11 chegaram junto com a parte 1/9 |
| 20/11 | 05:15 (cron UTC) | 525 min (início 14:00) | 14:04 | 14:03 e 14:04 (2 mensagens agrupadas) | WhatsApp 8/8 | atraso do cron do GitHub levou à D-040 |
| 20/11 | 05:45 (cron UTC, reserva) | 514 min (início 14:19) | — | — | — | "edição de hoje já entregue" em 13 s |
| 21/11 | 05:30 (disparo externo, cron-job.org) | 0 min | 05:39 | 05:32 a 05:39 (14 mensagens) | WhatsApp 16/16 | Gemini com HTTP 503 (10 sem resumo); Agência Câmara fora do ar; 43 jogos; o CallMeBot acrescentou um aviso próprio em 3 partes (D-041) |
| 21/11 | 05:15 e 05:45 (cron UTC, reserva) | 477 e 459 min | — | — | — | as duas viram "edição de hoje já entregue" |
| 22/11 | 05:30 (disparo externo) | 0 min | 05:37 | 05:31 a 05:38 (13 mensagens) | WhatsApp 14/14 | sem IA (nada novo); o CallMeBot pôs o aviso próprio nas 14 partes e o limite de 640 evitou cortes; 60 jogos; passou 1 oferta estrangeira (D-042); reservas do GitHub às 13:20 e 13:39 pularam |
| 23/11 | 05:30 (disparo externo) | 0 min | 05:35 | 05:32 a 05:35 (6 mensagens) | WhatsApp 10/10 | Ofertas com 3 itens brasileiros; passou 1 oferta estrangeira (corrigida, revisão da D-042); o CallMeBot passou a mostrar "messages left" (de 20 a 13 nas 10 partes) |
| 24/11 | 05:30 (disparo externo) | 0 min | 05:36 | 05:31 a 05:37 (9 mensagens) | WhatsApp 12/12 | Ofertas com 3 itens brasileiros; passou 1 oferta estrangeira ("Grab … for less than $90", corrigida, revisão da D-042); contador do CallMeBot de 12 a 1, é um total; as reservas das 05:15 e 05:45 rodaram com ~11 h de atraso e só registraram "já entregue" |
| 25/11 | 05:30 (disparo externo) | 0 min | 05:37 | 05:32 (só a parte 1) | WhatsApp 1/13 (as 13 com HTTP 200; contador do CallMeBot em 0) | falha silenciosa: nenhuma reserva acionada; edição enviada à mão pelo Telegram às 16:22 (2 mensagens); Agência Câmara fora do ar; corrigido na D-043 |

## Conclusão
Preenchida depois dos 14 dias: atraso típico e máximo, dias em que a reserva entrou e se 05:15 pode mudar.
