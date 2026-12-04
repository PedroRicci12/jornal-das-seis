# Entrega agendada: 14 dias de medição (Etapa 8, D-037)

A meta é a edição completa **até as 06:00** de Brasília. Como ficou no fim da medição:
- **Disparo principal:** o cron-job.org chama o `workflow_dispatch` do `edicao.yml` às **05:50** (às 05:30 até 27/11; D-040 e revisão de 27/11).
- **Reservas:** o cron do GitHub às **06:00 e 06:20** (05:15 e 05:45 até 27/11). Só enviam se a edição do dia ainda não saiu (`--uma-por-dia`) e se não forem sobra atrasada do dia anterior (revisão da D-037 de 02/12).
- **Canal:** o WhatsApp (CallMeBot) é tentado primeiro. Desde 25/11 a cota gratuita está zerada, então a edição chega pelo **Telegram**, com aviso (D-043).

## Como medir
- **Atraso de início:** a linha `atraso de início: N min (agendado HH:MM, início HH:MM)` no log do passo "Enviar a edição". A conta começa quando o Python inicia, então inclui ~1 min de preparação do job.
- **Hora da entrega:** a linha `entregue às HH:MM (Brasília)` no log.
- **Chegada:** o horário em que a última mensagem chegou no canal que entregou, informado pelo dono.
- **Canal:** WhatsApp, Telegram (reserva) ou e-mail. Também vale anotar partes puladas e se alguma reserva enviou.

## Registro

| Data | Execução | Atraso de início | Entregue (log) | Chegada | Canal | Observações |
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
| 26/11 | 05:30 (disparo externo) | 0 min | 05:31 | 05:31 (2 mensagens) | Telegram (WhatsApp: "Message not sent" na parte 1/13) | primeiro dia da reserva automática por falta de cota (D-043); 2 itens repetidos do reenvio manual de 25/11 |
| 27/11 | 05:30 (disparo externo) | 0 min | 05:31 | 05:31 (1 mensagem) | Telegram (WhatsApp sem cota) | Agência SP fora do ar (sem a seção Estado de SP); passou 1 lista de ofertas de Black Friday (corrigida, revisão da D-042); disparo trocado para 05:50 a partir de 28/11 |
| 28/11 | 05:50 (disparo externo) | 0 min* | 05:50 | 05:50 (2 mensagens) | Telegram (WhatsApp sem cota) | *o log diz "20 min" porque o corpo do cron-job.org ainda tinha `agendado=05:30`; passou 1 oferta "$799 this Black Friday" (corrigida); reservas às 14:16 e 14:39 pularam |
| 29/11 | 05:50 (disparo externo) | 0 min* | 05:50 | 05:50 (2 mensagens) | Telegram (WhatsApp sem cota) | *mesmo caso de 28/11; passou 1 lista de Cyber Monday (corrigida); reservas às 14:19 e 14:58 pularam |
| 30/11 | 05:50 (disparo externo) | 0 min | 05:50 | 05:50 a 05:51 (2 mensagens) | Telegram (WhatsApp sem cota) | dólar (BCB) fora do ar; 1 resumo nulo do Gemini; sem IA (nada novo); nenhuma oferta estrangeira |
| 01/12 | 05:50 (disparo externo) | 0 min | 05:50 | 05:50 (2 mensagens) | Telegram (WhatsApp sem cota) | passou 1 lista "Best … deals" (corrigida); resumos com "-ãncia" no lugar de "-ência" (checagem nova em `fidelidade.py`) |
| 02/12 | 06:00 de **01/12** (cron UTC, reserva) | -159 min (início 03:21) | **03:21** | 03:22 (2 mensagens) | Telegram (WhatsApp sem cota) | reserva de ontem atrasada ~21 h enviou a edição de hoje cedo demais; a reserva das 06:20 de 01/12 rodou às 04:04 e o disparo das 05:50 pulou ("já entregue"); entidades HTML escritas pelo Gemini derrubaram 3 resumos; as duas coisas corrigidas (revisão da D-037 de 02/12) |
| 03/12 | 05:50 (disparo externo) | 0 min | 05:50 | 05:50 (2 mensagens) | Telegram (WhatsApp sem cota) | Google AI Blog fora do ar; 10/10 resumos; nenhuma oferta estrangeira; as reservas de 02/12 não rodaram (descartadas pelo GitHub); as de 03/12 rodaram às 07:50 e 08:46 e pularam |

## Conclusão
- **Dias medidos:** 14 (de 20/11, primeiro disparo agendado, a 03/12).
  - **11 dias** com a edição completa antes das 06:00.
  - **1 atrasado:** 20/11, às 14:04, ainda dependendo só do cron do GitHub. Levou ao disparo externo (D-040).
  - **1 incompleto:** 25/11, só a parte 1. O CallMeBot zerou a cota e respondeu HTTP 200 sem entregar. Levou à D-043.
  - **1 adiantado:** 02/12, às 03:21, por uma reserva do dia anterior. Levou à revisão da D-037.
- **Disparo externo (cron-job.org):** 0 min de atraso de início nos 13 dias, de 21/11 a 03/12.
- **Cron do GitHub:** de 110 a 676 min de atraso, duas execuções descartadas (02/12) e uma que só rodou no dia seguinte. Serve apenas como reserva, depois do horário principal.
- **Duração da entrega:** de ~6 a 9 min pelo WhatsApp (até 16 partes, uma a cada 30 s) e de 20 a 41 s pelo Telegram. Por isso o disparo passou de 05:30 para 05:50.
- **Decisões que saíram da medição:** D-040 (disparo externo), D-041 (limite de 640 e nova tentativa do Gemini), D-042 e revisões (ofertas), D-043 (WhatsApp sem cota → Telegram), revisão da D-040 (05:50 e reservas depois) e revisão da D-037 (reserva de ontem).
- **Em aberto:** o WhatsApp só volta se a cota do CallMeBot voltar sem custo. A proteção contra reserva de ontem só foi testada nos testes automatizados, porque nenhuma reserva atrasada cruzou a meia-noite depois da correção.
