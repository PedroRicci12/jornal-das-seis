# Jornal das Seis

**Português** · [English](README.en.md)

Jornal pessoal entregue todo dia até as **06:00 (horário de Brasília)**, hoje pelo Telegram: notícias e decisões públicas resumidas por um LLM, montadas e enviadas por **GitHub Actions**, sem servidor próprio e **a custo zero**.

Projeto de portfólio da trilha AI Engineer. O foco é aprender automação em nuvem, coleta responsável de dados, integração com APIs de mensagem e uso de LLM com avaliação, registrando cada decisão.

> **Status:** concluído e em uso todo dia. As Etapas 0 a 9 estão concluídas; veja o [andamento](#andamento) e as [lições](#lições).

## Seções da edição
1. Notícias de IA
2. Modelos de IA: lançamentos e mudanças de modelos de várias empresas (só título e link)
3. Computadores
4. Tecnologia
5. Negócios: startups e empresas
6. Brasil: decisões do governo federal e do Congresso (leis, MPs, decretos, votações)
7. Justiça: STF, PF e decisões judiciais
8. Mundo: notícias internacionais
9. Estado de São Paulo: governo estadual e Alesp
10. Cidades: notícias e atos oficiais de 5 cidades escolhidas pelo dono (a lista fica fora do repositório)
11. Economia: indicadores do Banco Central + notícias (o Ibovespa entra pela notícia de fechamento da bolsa)
12. Cultura: cinema, streaming, música e livros
13. Ofertas: só promoções válidas no Brasil (preço em R$ ou loja que vende aqui), só título e link. Oferta do console Nintendo Switch 2 vira um alerta no topo da edição
14. Futebol: resultados de ontem e jogos de hoje de 10 competições do plano gratuito do football-data.org, com links de "onde assistir" (agenda do ge e lives da Cazé TV) quando há jogo no dia

Aos domingos, **A semana** chega numa mensagem à parte: um parágrafo por área (Brasil, Justiça, Mundo, Estado de SP, Economia, Cultura, IA), montado com os resumos diários que já passaram pelas checagens de fidelidade, com o Gemini só escolhendo os destaques entre as notícias que podem passar pelo LLM; os títulos de Computadores, Tecnologia e Negócios da semana; e a Economia com o valor do começo e do fim da semana. A seção Cidades fica de fora.

## Como funciona
```
GitHub Actions (disparo 05:50 pelo cron-job.org; reserva no cron do GitHub)
  → coletores por fonte (RSS e APIs públicas)
  → normalização (Pydantic) → deduplicação contra o estado
  → resumo (Gemini Flash-Lite, plano gratuito; sem cota → trecho da fonte)
  → montagem por seção
  → entrega até 06:00: WhatsApp (CallMeBot, sem cota desde 25/11) → Telegram → e-mail
```
- **Resumidor** e **Canal** são interfaces (`typing.Protocol`); as implementações são trocáveis e testadas com fakes.
- O resumo só pode usar o texto da fonte, e a saída é validada com Pydantic. Haverá um teste de fidelidade numa amostra fixa de notícias.
- Números de economia vêm só da API do Banco Central.

### Diagrama
```mermaid
flowchart TD
    A["cron-job.org 05:50<br/>(workflow_dispatch)"] --> W
    B["cron do GitHub 06:00 e 06:20<br/>(reserva)"] --> W
    W["GitHub Actions: edicao.yml"] --> T{"edição de hoje já saiu?<br/>ou sobra de ontem?"}
    T -- sim --> FIM["nada a fazer"]
    T -- não --> C["coletores: RSS, APIs do BCB,<br/>Senado, Hacker News, football-data.org"]
    C --> D["deduplicação contra o estado<br/>(branch estado: só hashes e datas)"]
    D --> F["filtro de ofertas: brasileira vai para Ofertas,<br/>estrangeira sai"]
    F --> S["seleção: 3 por seção"]
    S --> G["Gemini Flash-Lite + checagens de fidelidade<br/>(reprovado volta ao trecho da fonte)"]
    G --> M["montagem e divisão em mensagens"]
    M --> Z["WhatsApp (CallMeBot)"]
    Z -- "falha, 403, fila ou sem cota" --> TG["Telegram, edição completa com aviso"]
    TG -- falha --> E["e-mail"]
    Z --> R["grava o estado"]
    TG --> R
    E --> R
```

## Custo zero
Nenhum serviço exige cartão, e cada um foi conferido na documentação oficial antes de entrar.

| Serviço | Uso | Por que é gratuito |
|---|---|---|
| GitHub Actions | agendamento, CI | cota gratuita; sem forma de pagamento, o GitHub bloqueia o uso ao esgotar em vez de cobrar |
| CallMeBot | WhatsApp | API gratuita para uso pessoal, só para o próprio número. A cota gratuita é um total: zerou em 25/11, e depois disso a API responde "Message not sent" e convida a assinar. Assinar está fora da regra de custo zero, então a edição vai para o Telegram |
| Telegram Bot API | canal efetivo desde 25/11 | gratuita |
| cron-job.org | dispara o workflow às 05:50 | gratuito, mantido por doações, sem cartão |
| Gemini API | resumos (Etapa 6) | plano gratuito; o conteúdo enviado pode ser usado pelo Google, por isso só enviamos notícias públicas |
| football-data.org | futebol (Etapa 4) | plano gratuito ("Free Forever", 10 chamadas/min); usamos 10 das 12 competições gratuitas |

## Privacidade e segredos
- Chaves, telefone e `chat_id` ficam no `.env` local (modelo em [`.env.example`](.env.example)) e nos secrets do GitHub. Nunca entram no repositório nem nos logs.
- Os logs passam por um filtro que remove segredos, inclusive nas formas URL-encoded, que escapam da máscara do GitHub.
- Hooks de pre-commit: **gitleaks** e uma **guarda de dados pessoais** que compara cada commit com os valores reais do `.env`. O CI também roda o gitleaks no histórico inteiro.

## Andamento
- [x] **Etapa 0: fundação.** uv, Ruff, pytest sem rede, CI, interfaces `Canal` e `Resumidor`, primeiras mensagens no WhatsApp e no Telegram, guarda de dados pessoais. Em andamento: teste de uma semana dos limites do CallMeBot ([protocolo](docs/callmebot-teste.md)). Primeiro achado: uma mensagem de 1.000 caracteres chegou cortada no 767º caractere, mesmo com HTTP 200.
- [x] **Etapa 1: levantamento de fontes.**
  - 31 candidatas testadas com um verificador reprodutível (`robots.txt` pela RFC 9309, uma requisição por fonte) e com os termos de uso lidos.
  - 8 fontes excluídas: por `robots.txt`, por termos que proíbem scraping ou uso por IA, ou por falta de feed.
  - Fontes sem termos localizados entram só com título + link, sem passar pelo LLM.
  - Detalhes em [`docs/fontes.md`](docs/fontes.md).
- [x] **Etapa 2: coletores de tecnologia e economia.**
  - Interface `Coletor` e coletores RSS/Atom, Hacker News (API oficial) e Banco Central (SGS), com falha isolada por fonte.
  - Normalização: id estável sem parâmetros de rastreamento, HTML removido, janela de 36 h, itens repetidos removidos.
  - Fontes no modo "título" nem guardam o conteúdo.
  - Testes com fixtures sintéticas. Na primeira coleta real, dois bugs apareceram (Selic com data futura, rastreadores da BBC) e viraram testes.
  - `python -m jornal_das_seis coletar` mostra a coleta sem enviar nada.
- [x] **Etapa 3: coletores de Brasil, São Paulo e cidades.**
  - Agências oficiais (Agência Brasil, Câmara, Senado e Agência SP) e votações do Senado pela API nova (a antiga foi desativada em 2026).
  - Cidades como **fontes privadas**: a configuração fica fora do repositório (secret no Actions), os logs públicos mostram só "cidade N" e a guarda de dados pessoais bloqueia o nome de uma cidade num commit.
  - Limitações registradas: diários oficiais sem fonte estável, Alesp só via Agência SP, API da Câmara instável.
- [x] **Etapa 4: futebol das 10 competições.**
  - Uma requisição ao football-data.org com o token no cabeçalho; resultados de ontem e jogos de hoje decididos pela data de Brasília.
  - Placar só de jogo encerrado (sem placar nunca vira 0 x 0) e nada de futebol passa pelo LLM.
  - Testar na API real revelou que o `dateTo` é exclusivo, e a primeira versão perderia jogos noturnos.
- [x] **Etapa 5: deduplicação, estado e montagem da edição.**
  - Deduplicação por link ou título normalizado, contra o estado de 30 dias. O estado guarda só hashes e datas, nunca títulos.
  - 3 itens por seção em rodízio entre fontes, formatação para WhatsApp e divisão em mensagens de no máximo 700 caracteres, sem partir item.
  - Comando `edicao` e `/edicao-teste` no Claude Code: a edição de hoje gerada localmente, sem enviar.
- [x] **Etapa 6: resumo com Gemini, teste de fidelidade e medição de cota.**
  - Gemini Flash-Lite gratuito por HTTP direto (Interactions API), com saída estruturada validada por Pydantic.
  - Checagens locais: todo número e nome do resumo precisa estar na fonte; o reprovado volta ao trecho "(sem resumo)". Na primeira edição real, isso barrou um caractere corrompido pelo modelo.
  - Subtítulo curto da fonte (até 150 caracteres, em português) sai como está, sem LLM (D-048, 22/12). Um prompt que pedia "um fato além do título" foi testado e reprovado na revisão de fidelidade.
  - Amostra fixa: 10/10 nas checagens; revisão do subagente com 9 ok e 1 exagero leve ([relatório](docs/avaliacao.md)).
  - Cota esgotada ou erro nunca derrubam a edição. Tokens medidos: ~1,3 mil de entrada por edição, numa cota de 500 requisições/dia.
  - Filtro de promoções antes da seleção.
- [x] **Etapa 7: envio com reserva automática.**
  - WhatsApp → Telegram → e-mail (Gmail SMTP). Na primeira falha, a edição inteira vai para o próximo canal, com um aviso.
  - Cada canal recebe a edição redividida no próprio limite (700, 4.096, uma mensagem). No Telegram, a formatação vira HTML.
  - O estado só é gravado depois de uma entrega completa; `enviar` só envia com `--confirmar`.
  - **O mistério do HTTP 403** ([relato](docs/callmebot-teste.md)): de 12 a 18/11, o WhatsApp recusou uma parte de cada edição, com qualquer intervalo (10 s a 10 min). As hipóteses de limite de taxa e de cota diária caíram uma a uma. Sondas de conteúdo (bissecção do texto recusado) acharam a causa: o filtro de segurança do CallMeBot barra `R$ (`, que estava na linha do dólar. O dólar passou a sair como `R$ 5,79`, o canal neutraliza `$ (`, troca `'` e `"` (que o CallMeBot apaga) pelos tipográficos, e uma parte recusada é pulada sem derrubar o resto (D-036).
  - Resultado: em 18/11, a edição completa (8 partes) chegou inteira no WhatsApp, sem reserva. Limite de tamanho medido: 768 caracteres, cortados mesmo com HTTP 200.
- [x] **Etapa 8: entrega agendada e 14 dias de medição.**
  - Workflow `edicao.yml` com o estado na branch `estado`. O cron do GitHub atrasou de 2 a 11 h, então o disparo principal virou externo (cron-job.org, às 05:50), e o cron ficou como reserva às 06:00 e 06:20.
  - A cota gratuita do CallMeBot acabou em 25/11, e ele passou a responder HTTP 200 sem entregar. O código agora lê o "Message not sent" da resposta e leva a edição completa ao Telegram, com aviso.
  - Seção Ofertas: promoção válida no Brasil fica, estrangeira sai. O filtro foi ajustado a cada caso real (Black Friday, Cyber Monday, "Best … deals").
  - Resumos: novas checagens para grafia impossível ("-ãncia") e decodificação de entidades HTML escritas pelo modelo.
  - Resultado dos 14 dias ([medição](docs/entrega-agendada.md)): 11 dias completos antes das 06:00, 1 atrasado (antes do disparo externo), 1 incompleto (cota do CallMeBot) e 1 adiantado (uma reserva do dia anterior, já corrigida). O disparo externo teve 0 min de atraso em todos os 13 dias.
- [x] **Etapa 9: documentação final e publicação.**
  - Diagrama completo, seção de lições e READMEs finais.
  - Varredura final do histórico (guarda de dados pessoais e gitleaks), sem achados.
  - Publicação por um repositório novo, com o histórico já limpo. O original, com os PRs antigos, ficou privado e arquivado (D-044).

## Lições
- **HTTP 200 não quer dizer "entregue".** O CallMeBot cortava mensagens em 768 caracteres, deixava partes na fila (HTTP 210) e, sem cota, respondia 200 sem enviar. Só lendo o corpo da resposta ("Message not sent") deu para acionar o Telegram (D-038, D-043).
- **Um 403 pode ser o conteúdo, não o volume.** O filtro de segurança do CallMeBot barrava `R$ (` e `’Or (`. As sondas por bissecção do texto acharam a causa depois que as hipóteses de limite de taxa caíram (D-036, D-038).
- **Agendamento na nuvem atrasa.** O cron do GitHub atrasou até 11 h e descartou execuções. O disparo externo teve 0 min de atraso em 13 dias, e o cron virou reserva com trava de "uma edição por dia" e de "sobra de ontem" (D-037, D-040, [medição](docs/entrega-agendada.md)).
- **Saída de LLM precisa de checagem determinística.** Número ou nome fora da fonte, grafia impossível ("-ãncia"), entidades HTML e resumos vazios apareceram em edições reais. Checagens baratas devolvem o trecho da fonte em vez de publicar o erro ([avaliação](docs/avaliacao.md)).
- **Heurística cresce com casos reais.** O filtro de ofertas foi ajustado a cada título que escapou, e cada caso real virou teste antes da correção (D-042).

As decisões, com alternativas e trade-offs, estão em [`docs/decisions.md`](docs/decisions.md).

## Rodar localmente
Requer [uv](https://docs.astral.sh/uv/). O uv instala o Python 3.14 do projeto.

```bash
uv sync                      # dependências
uv run pytest                # testes (rede bloqueada)
uv run ruff check .          # lint
uv run pre-commit install    # hooks (gitleaks + guarda de dados pessoais + Ruff)
```

Coleta real das fontes e edição de hoje, sem enviar nada:
```bash
uv run python -m jornal_das_seis coletar --secao ia
uv run python -m jornal_das_seis edicao
```
No Claude Code, `/edicao-teste` faz o mesmo e resume o resultado.

Mensagem de teste (copie `.env.example` para `.env` e preencha antes):
```bash
uv run python -m jornal_das_seis enviar-teste --canal console
uv run python -m jornal_das_seis enviar-teste --canal whatsapp --tamanho 500
```

## Stack
Python 3.14 · uv · httpx · Pydantic / pydantic-settings · pytest · Ruff · pre-commit · gitleaks · GitHub Actions

## Feito com Claude Code
Desenvolvido com o [Claude Code](https://claude.com/claude-code) em modo de aprendizado: plano antes de código, decisões registradas e cada commit revisado e aprovado pelo autor.

## Licença
[MIT](LICENSE)
