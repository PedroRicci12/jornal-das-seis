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

## Conclusão
Preenchida depois dos 14 dias: atraso típico e máximo, dias em que a reserva entrou e se 05:15 pode mudar.
