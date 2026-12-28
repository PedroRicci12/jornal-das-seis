# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## O projeto
"Jornal das Seis": jornal pessoal entregue ao dono todo dia até as 06:00 (America/Sao_Paulo); o WhatsApp é tentado primeiro, mas desde 25/11/2026 a cota do CallMeBot acabou e a edição chega pelo Telegram (D-043); sem servidor próprio e com o PC dele desligado. Roda em GitHub Actions agendado e vai para o portfólio dele (trilha AI Engineer). **O objetivo principal é aprender**: automação em nuvem, coleta responsável, APIs de mensagem, LLM com avaliação e Git. Explique cada decisão e não pule etapas.

Seções: IA, Modelos de IA (lançamentos e mudanças de modelos, só título, `modelos_ia.py`, D-049), Computadores, Tecnologia, Negócios (D-047), Brasil (governo federal e Congresso), Justiça (D-047), Mundo (D-047), Estado de SP (governo e Alesp), Cidades (5 cidades do dono; a lista **não** vai para arquivos versionados porque indica onde ele mora: fica na memória local do Claude Code e, a partir da Etapa 3, em configuração fora do repositório), Economia (indicadores só da API do Banco Central + notícias; o Ibovespa entra só por notícia, que ocupa a 1ª vaga, D-047), Cultura (D-047), Ofertas (só promoções válidas no Brasil, criada pelo filtro, D-042), Alerta Switch 2 (oferta brasileira do console, no topo da edição, D-045), A semana (só aos domingos, numa mensagem própria: um parágrafo por área (Brasil, Justiça, Mundo, SP, Economia, Cultura, IA) montado com os resumos diários já checados, com o Gemini só escolhendo os ids entre itens do modo resumo, "Também na semana" sem LLM, sem Cidades, e Economia início × fim, D-046), Futebol (10 competições do plano gratuito do football-data.org, ver D-012: resultados de ontem e jogos de hoje). Fontes escolhidas e modo de cada uma (resumo ou só título): `docs/fontes.md`.

O plano por etapas (0 a 9) fica no histórico de PRs, e as decisões tomadas ficam em `docs/decisions.md`. Uma branch por etapa: `etapa-N/<nome>`.

## Arquitetura (alvo; nem tudo existe ainda)
Pipeline executado pelo workflow agendado: **coletores por fonte** (RSS e APIs públicas) → normalização em `Item` (Pydantic) → **deduplicação** contra o arquivo de estado (IDs já enviados) → **Resumidor** → montagem por seção → **Canal**.

- `Resumidor` e `Canal` são `typing.Protocol`. Implementações concretas são trocáveis e os testes usam fakes.
- Resumidor principal: Gemini Flash-Lite no plano gratuito, vários itens por chamada. Sem cota → `ResumidorSemResumo` (trecho do RSS marcado "sem resumo"). Trecho em português com até 150 caracteres sai direto da fonte, sem LLM (D-048, `resumidor.trecho_direto`). O resumo **só pode usar o texto da fonte**, com saída estruturada validada por Pydantic. Registrar requisições e tokens por edição.
- Canais: WhatsApp via CallMeBot (principal) → Telegram (reserva automática, com aviso) → e-mail. A Cloud API oficial do WhatsApp está fora porque exige pagamento.
- Workflow: disparo às 05:50 (o cron do Actions pode atrasar, por isso o disparo é externo), edição pronta até 06:00. Cron só roda no branch padrão e é desativado após 60 dias sem atividade em repo público.

## Comandos
```bash
uv sync                                   # instala dependências (inclui grupo dev)
uv run pytest                             # todos os testes (rede bloqueada por pytest-socket)
uv run pytest tests/test_x.py::test_y     # um teste
uv run ruff check . --fix                 # lint
uv run ruff format .                      # formatação
uv run python -m jornal_das_seis coletar [--secao ia]   # coleta real e relatório (não envia, sem LLM)
uv run python -m jornal_das_seis edicao [--sem-llm] [--com-fontes ARQ]  # edição de hoje (não envia, não grava estado)
uv run python scripts/avaliar_fidelidade.py --relatorio ARQ  # teste de fidelidade na amostra fixa (usa a cota do Gemini)
uv run python -m jornal_das_seis enviar [--confirmar] [--pular-whatsapp] [--intervalo-whatsapp S] [--diagnostico ARQ] [--uma-por-dia] [--publico] [--agendado-para HH:MM]  # ENVIA de verdade só com --confirmar; peça OK ao dono antes
```
Fontes ativas: `fontes/fontes.toml` (uma `[[fonte]]` por fonte, com `modo` e `idioma`). As cidades são **fontes privadas** em `fontes/cidades.local.toml` (fora do Git; no Actions, secret `FONTES_CIDADES`), carregadas por `carregar_todas_fontes` e mostradas em log público só como "cidade N" (`coletar_todas(..., publico=True)`). Coletores em `src/jornal_das_seis/coletores/` implementam o Protocol `Coletor` e devolvem `Item` (notícia), `Indicador` (BCB) ou `Partida` (futebol). Só `Item` com `modo="resumo"` pode ir ao LLM. `coletar_todas` isola falhas por fonte.
O README existe em português (`README.md`) e inglês (`README.en.md`): ao fechar cada etapa, atualize os dois.

Workflow agendado (`.github/workflows/edicao.yml`, D-037/D-040): disparo principal externo às 05:50 (cron-job.org → `workflow_dispatch` com `agendado=05:50`); reserva no cron do GitHub às 06:00 e 06:20 em Brasília, depois do principal (cron em UTC: `0 9` e `20 9`; sem horário de verão), `enviar --confirmar --uma-por-dia --publico`, estado trazido e gravado na branch `estado`; secrets com os mesmos nomes do `.env` + `FONTES_CIDADES`. Medição dos 14 dias em `docs/entrega-agendada.md`.
CI (`.github/workflows/ci.yml`) roda `uv sync --locked`, `ruff check`, `ruff format --check` e `pytest`. Se mudar dependências, commite o `uv.lock` atualizado.

Edição local sem enviar: `/edicao-teste` (`.claude/commands/edicao-teste.md`); `edicao --domingo` força o bloco da semana (D-046: `Estado.semana` guarda só seções públicas por 14 dias, com `modo` e `texto`; `semana.montar_semana` + `RedatorSemanalGemini` em `resumidores/gemini.py` com prompt `semana_v2`). Pipeline da edição: `deduplicar` → `corrigir_secoes` (`editorias.py`, D-050: a editoria do link decide a seção no InfoMoney e na Agência Brasil) → `tratar_promocoes` (`filtros.py`, D-042: oferta brasileira vai para Ofertas, estrangeira sai; D-045: oferta brasileira do console Switch 2 vai para `Secao.ALERTA`, no topo e sem limite de vagas) → `separar_modelos` (`modelos_ia.py`, D-049) → `selecionar` (3 por seção; Modelos de IA até 5, 2 por empresa) → resumidor → `montar_blocos` → `dividir_mensagens` (limite 640, D-023/D-041), em `edicao.gerar_edicao`. O estado (`estado.py`) guarda só hashes e datas e **só é gravado depois de um envio bem-sucedido**. Resumo: `resumidores/gemini.py` (Interactions API, prompt em `src/jornal_das_seis/prompts/`, checagens em `fidelidade.py`); erro temporário (500/502/503/504 ou rede) ganha 1 nova tentativa em 30 s (D-041); qualquer outra falha cai para "(sem resumo)". Subagente `revisor-fidelidade` (`.claude/agents/`) revisa fonte × resumo. Ao mudar prompt ou modelo, rode a avaliação e atualize `docs/avaliacao.md`. Entrega: `entrega.entregar_e_registrar` (WhatsApp → Telegram → e-mail, edição completa em cada um; D-036: 403 do CallMeBot é texto barrado, ex. `R$ (`, então a parte é pulada e o Telegram recebe a completa com aviso; o canal neutraliza `$ (` e troca `'`/`"` retos, que o CallMeBot apaga, pelos tipográficos, fora dos links, e `’Or (` vira `’Or [` (D-038); HTTP 210 = aceita na fila: o WhatsApp segue e o Telegram também recebe a completa com aviso; estado registrado se algo chegou; D-043: HTTP 200 com "Message not sent" no corpo = cota do CallMeBot zerada, vira falha e o Telegram recebe a completa), canais em `canais/` com `limite_caracteres`.

## Regra inegociável: custo zero
Nenhum centavo, nenhum serviço que peça cartão. Antes de adotar qualquer serviço, confirme na **documentação oficial** que o uso previsto é gratuito e que, ao passar da cota, o serviço **recusa** em vez de cobrar. Se algo só funciona pagando, avise e proponha alternativa gratuita.

## Privacidade e segredos (repositório e logs do Actions são públicos)
- Nenhum dado pessoal do dono em arquivo versionado, log ou mensagem de commit: telefone, `chat_id`, e-mail, nome completo, caminhos `C:\Users\...`. Para autoria use o handle `PedroRicci12`. Atenção a ferramentas que copiam o `git config` sozinhas (o `uv init` fez isso).
- Telefone e `chat_id` são tratados como segredos, junto com as chaves do CallMeBot, Gemini, football-data.org e o token do Telegram. Ficam em `.env` local (modelo em `.env.example`) e nos secrets do GitHub.
- Hooks de pre-commit (`gitleaks` + `scripts/guarda_dados_pessoais.py`) bloqueiam commits que contenham os valores do `.env`, no diff ou na mensagem. Para varrer todo o histórico: `uv run python scripts/guarda_dados_pessoais.py --historico`. A saída mostra só o nome da variável, nunca o valor.
- **Publicação (D-044):** o repositório de trabalho é o público `PedroRicci12/jornal-das-seis`, criado com o histórico já limpo. O original, com os PRs e logs antigos, virou `jornal-das-seis-privado` (privado e arquivado; não receber commits). Tudo o que entra aqui é público: guarda e gitleaks em cada commit, e se algo vazar, remover (reescrita de histórico + rotação de chaves) na hora.
- **Não leia o `.env`** (bloqueado em `.claude/settings.json`). O dono preenche. Scripts que imprimem `chat_id` ou chaves, ele roda no próprio terminal.
- A chave do CallMeBot vai na query string e o token do Telegram vai no caminho da URL. Por isso: **nunca registrar URLs de envio em log**, manter os loggers `httpx`/`httpcore` em WARNING e não propagar `str()` de exceções do httpx, que trazem a URL. O GitHub só mascara o valor exato de um secret: `+55...` URL-encoded (`%2B55...`) escapa da máscara.

## Coleta responsável
- Para cada fonte, verificar termos de uso e `robots.txt`. Se a fonte proíbe coleta automatizada, não a usamos.
- Prefira RSS e APIs oficiais a raspar HTML. Use uma requisição por fonte por edição, timeout em toda requisição e um User-Agent que identifique o projeto (sem e-mail pessoal).
- Nunca invente URL de feed: teste cada uma antes de usar.

## Testes
- Testes primeiro. Não pode haver rede nos testes: use respostas salvas em `tests/fixtures/` e mocks com `httpx.MockTransport`. Gemini, CallMeBot e Telegram são sempre mockados nos testes unitários.
- Cobrir: coletores com respostas salvas, deduplicação, divisão de mensagens no limite do canal, montagem da edição, falha isolada de uma fonte, queda do WhatsApp indo para o Telegram, falta de cota do Gemini e ausência de segredos em logs e erros.

## Como trabalhar com o dono (modo aprendizado)
- **Plano antes de código** (modo de planejamento) e espere o OK. Se ele questionar, responda com argumentos.
- Decisões (dedup, estado, modelo/prompt, formato, critérios de reserva): apresente alternativas, trade-offs e uma recomendação. **Ele decide.** Registre em `docs/decisions.md`.
- Git: Conventional Commits **em inglês**. Antes de cada commit, mostre e explique o `git diff` e espere o OK. PR com `gh`. **Não adicione Co-Authored-By, "Generated with Claude Code" nem link de sessão** em commits ou PRs.
- Honestidade: nunca invente notícias, placares, URLs, limites ou horários de entrega. Se algo não rodou ou não foi verificado, diga.
- Ao fechar cada etapa: 5 linhas do que ele aprendeu + 2 perguntas de entrevista.
