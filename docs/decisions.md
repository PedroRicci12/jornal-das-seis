# Registro de decisões

Cada decisão traz o contexto, as alternativas, a escolha e o porquê. O dono do projeto decide; o Claude Code propõe.

---

## D-001 · Python 3.14 (Etapa 0, 2026-11-06)
- **Contexto:** a proposta inicial era Python 3.12.
- **Alternativas:**
  - 3.12: em correções só de segurança desde 2025.
  - 3.14: em bugfix até 2030.
  - 3.15: lançado em outubro de 2026, o ecossistema ainda está alcançando.
- **Escolha:** 3.14. O uv instala essa versão por projeto, sem mexer no Python do sistema.
- **Fonte:** devguide.python.org/versions.

## D-002 · Interfaces com `typing.Protocol` (Etapa 0)
- **Alternativas:** classes abstratas (ABC) ou `Protocol`.
- **Escolha:** `Protocol`. É tipagem estrutural: qualquer classe com o método certo cumpre a interface, e os fakes de teste não precisam herdar nada. ABC só compensaria se houvesse código compartilhado na classe base.

## D-003 · Configuração com `pydantic-settings` e `SecretStr` (Etapa 0)
- **Alternativas:** `os.environ` direto, `python-dotenv` ou `pydantic-settings`.
- **Escolha:** `pydantic-settings`. Lê o `.env` local e as variáveis de ambiente do Actions com o mesmo código. Com `SecretStr`, os valores aparecem como `**********` em `repr` e em logs.
- **Regra:** telefone e `chat_id` também são `SecretStr`, porque são dados pessoais.

## D-004 · Testes sem rede (Etapa 0)
- **Alternativas para mock de HTTP:** `respx` ou `httpx.MockTransport`.
- **Escolha:** `httpx.MockTransport`, que é nativo do httpx: uma dependência a menos. Além disso, o `pytest-socket` (`--disable-socket`) faz falhar qualquer teste que tente abrir conexão, e há um teste garantindo que esse bloqueio está ativo.

## D-005 · Proteção de segredos em logs (Etapa 0)
- **Contexto:** os logs do Actions de um repositório público são públicos. O GitHub mascara o valor exato de cada secret, mas não as formas codificadas: o telefone `+55…` vira `%2B55…` na query string do CallMeBot.
- **Medidas:**
  - `Redator`, um filtro no handler de log que cobre o valor cru e as formas URL-encoded.
  - Loggers `httpx` e `httpcore` em WARNING, porque em INFO o httpx registra a URL completa.
  - Os canais relançam erros como `ErroDeEnvio(...) from None`, sem a URL.
  - gitleaks no pre-commit e no CI, varrendo o histórico inteiro.

## D-006 · Licença MIT e repositório privado até o fim da Etapa 0
- **Escolha:** MIT, a licença padrão de portfólio, com o handle `PedroRicci12` em vez do nome completo. O repositório só fica público depois da varredura do gitleaks no histórico e de uma revisão manual.

## D-007 · Ações do CI pinadas por SHA (Etapa 0)
- **Contexto:** uma tag (`v7`) pode ser movida para outro commit. Um SHA de commit não muda.
- **Escolha:** `actions/checkout` e `astral-sh/setup-uv` pinados por SHA, com a versão em comentário. O gitleaks é baixado do release oficial com SHA-256 conferido.
- **Custo:** atualizar à mão, o que vale reavaliar a cada etapa.

## D-008 · Guarda de dados pessoais e publicação só no fim (Etapa 0, 2026-11-09)
- **Contexto:** o gitleaks reconhece *formatos* de segredo, mas não sabe que um telefone ou um `chat_id` são do dono. Uma varredura de todo o histórico, dos logs do CI e do PR 1 não encontrou nenhum valor do `.env`.
- **Escolha:**
  - Hook local que compara o diff em stage e a mensagem de commit com os valores reais do `.env`, nas formas crua, URL-encoded e de telefone (só dígitos, sem DDI, `XX XXXXX-XXXX`).
  - O hook imprime só o nome da variável.
  - O modo `--historico` varre todas as refs.
- **Publicação:** o repositório fica privado até a Etapa 9. Lá, a varredura é refeita; se algo tiver vazado, removemos (reescrita de histórico + rotação de chaves) antes de publicar.
- **Autoria:** o nome nos metadados dos commits continua, porque já é público no perfil do GitHub.
- **Limite:** a guarda só protege o que está no `.env` desta máquina e só roda onde os hooks estão instalados.
- **Revisão (Etapa 8):** depois de uma varredura completa do histórico pedida pelo dono, o nome nos metadados dos commits passou a ser o handle `PedroRicci12`. O histórico foi reescrito com `git filter-repo --mailmap`, e o `git config user.name` local também usa o handle.

## D-009 · Lista de cidades fora do repositório (Etapa 0, 2026-11-09)
- **Contexto:** a seção Cidades lista 5 municípios que, juntos, indicam a região onde o dono mora. Não é um segredo como uma chave, mas é dado de localização.
- **Escolha:**
  - Os nomes saem do README e do CLAUDE.md.
  - Na Etapa 3, a lista e os identificadores das fontes municipais vão para configuração fora do repositório: `.env` local e secret ou variável do GitHub.
  - Até lá, a lista fica só na memória local do Claude Code.
- **Pendência:** a lista ainda aparece no histórico, no commit que criou o CLAUDE.md. O repositório é privado. Na Etapa 9, antes de publicar, decidimos se reescrevemos o histórico para removê-la.
- **Trade-off:** coletores municipais com feeds de prefeituras podem revelar as cidades pelas URLs. A Etapa 3 precisa levar isso em conta, por exemplo mantendo as URLs também na configuração.
- **Revisão (Etapa 8):** a pendência foi resolvida no repositório. A lista de cidades saiu do histórico com `git filter-repo --replace-text`, na mesma reescrita da D-008.
  - **Ainda pendente para a Etapa 9:** o GitHub guarda os commits antigos nas refs dos PRs (`refs/pull/N`), que o dono não consegue apagar. Por isso a recomendação é publicar a partir de um repositório novo e limpo.
  - O backup local feito antes da reescrita também contém a lista e deve ser apagado quando o dono quiser.

## D-010 · Fontes com termos não localizados: só título + link (Etapa 1, 2026-11-10)
- **Contexto:** seis fontes passam no `robots.txt`, mas não achei termos de uso com regras de conteúdo. Ao mesmo tempo, quatro publicações proíbem explicitamente scraping ou uso por IA, e o nosso resumo passa por um LLM.
- **Alternativas:**
  - só fontes com permissão clara: perde quase todo o conteúdo de Tecnologia e Computadores em português;
  - tratar como permitidas: o mais completo, mas assume uma permissão que não foi vista;
  - **entrar sem LLM**.
- **Escolha:** entram no modo **título**, só com título e link. O conteúdo não vai para o Gemini. Fontes cujos termos proíbem coleta ou IA ficam de fora.
- **Revisão:** se uma fonte publicar termos permitindo, ela pode passar para o modo **resumo**.
- **Revisão (21/12):** o resumo da semana da D-046 (versão de 16/12) mandava ao Gemini também os **títulos** das fontes deste modo, o que fere esta decisão. Corrigido na revisão da D-046: só itens do modo resumo vão ao LLM, com teste de regressão.

## D-011 · Português e inglês (Etapa 1)
- **Escolha:** inglês é aceito em IA, Tecnologia, Computadores e Economia internacional. O resumo sai sempre em português.
- **Por quê:** as fontes oficiais de IA (Google, OpenAI, Hugging Face) publicam em inglês.

## D-012 · Futebol: 10 das 12 competições gratuitas (Etapa 1)
- **Contexto:** o plano gratuito do football-data.org passou de 7 para 12 competições.
- **Escolha:**
  - as 7 originais: Brasileirão Série A, Premier League, LaLiga, Serie A italiana, Bundesliga, Ligue 1 e Champions League;
  - mais Championship, Copa do Mundo e Eurocopa.
- **Fora:** Primeira Liga e Eredivisie.

## D-013 · 5 itens por seção como ponto de partida (Etapa 1)
- **Escolha:** até 5 itens por seção, cerca de 40 por edição. O ajuste fino fica para a Etapa 5, com a edição montada e os limites do CallMeBot medidos.

## D-014 · Hacker News: exceção de 1 + 5 requisições (Etapa 2, 2026-11-10)
- **Contexto:** a regra é uma requisição por fonte por edição. A API oficial do Hacker News só entrega a lista de ids (`topstories`), e cada título exige mais uma requisição.
- **Escolha:** 1 requisição da lista + detalhes dos 5 primeiros (`max_itens = 5`), na API oficial, feita para acesso programático.
- **Alternativa recusada:** feeds RSS de terceiros que espelham o HN, porque são outro serviço com outros termos.

## D-015 · Janela de 36 h nos coletores RSS (Etapa 2)
- **Contexto:** feeds como OpenAI (1.375 itens) e Hugging Face (901) trazem o histórico inteiro.
- **Escolha:** só itens publicados nas últimas 36 h, para cobrir atraso do cron e feeds que publicam de madrugada. Na Etapa 5, a deduplicação contra o estado vai impedir repetição, e a janela pode ser revista.

## D-016 · Fixtures sintéticas (Etapa 2)
- **Contexto:** testes de coletor precisam de respostas salvas, mas o repositório vai ser público e o conteúdo dos feeds tem direito autoral.
- **Escolha:** as fixtures imitam a **estrutura** real (RSS do WordPress, Atom, JSON do HN e da SGS) com **texto inventado**. Casos reais que quebraram o código, como a Selic com data futura e os parâmetros `at_*` da BBC, viram testes com dados sintéticos equivalentes.

## Nota técnica · Séries do BCB pedidas por intervalo (Etapa 2)
- Na primeira coleta real, `ultimos/1` da série 432 (Selic meta) devolveu **09/12/2026**, porque a série vem preenchida até a próxima reunião do Copom.
- Agora o coletor pede os últimos 90 dias **até hoje** e usa o último ponto com data até hoje. Os 90 dias cobrem séries mensais como o IPCA.

## D-017 · Leis, MPs e decretos via notícias oficiais (Etapa 3, 2026-11-10)
- **Contexto:** o INLABS (Diário Oficial da União) estava em manutenção, e o Diário Oficial de SP só tem uma API interna, sem documentação.
- **Escolha:** a seção Brasil usa Agência Brasil (política), Agência Câmara, Agência Senado e a API de votações do Senado. Os diários oficiais ficam pendentes até haver fonte estável e documentada.

## D-018 · Alesp só pela Agência SP, por enquanto (Etapa 3)
- **Contexto:** a Alesp não tem RSS. Os dados abertos dela são arquivos XML completos, de 29 a 81 MB, regenerados todo dia.
- **Escolha:** sem fonte própria por enquanto. A Alesp aparece quando a Agência SP noticia. **Limitação registrada.**

## D-019 · Cidades como fontes privadas (Etapa 3)
- **Escolha:**
  - as fontes municipais ficam em `fontes/cidades.local.toml` (fora do Git) e, no GitHub Actions, no secret `FONTES_CIDADES`;
  - toda fonte desse arquivo é marcada `privada` e ganha um rótulo ("cidade 1", "cidade 2"…);
  - no modo público (Actions), falhas aparecem só pelo rótulo, e o Redator dos logs recebe nomes, cidades e endereços para mascarar;
  - declarar `privada = true` no arquivo público é erro;
  - a guarda de dados pessoais passou a conhecer as fontes privadas, e um nome de cidade num commit é bloqueado.
- **Modo:** os 3 portais com RSS não publicam termos de uso, então entram como **título** (D-010).
- **Fora:** 2 cidades sem feed. Querido Diário segue pendente (falha de TLS em 10/11).

## Nota técnica · Votações do Senado: endpoint novo (Etapa 3)
- O endpoint `/dadosabertos/plenario/lista/votacao/{data}` foi desativado. O próprio XML dele indica a desativação completa em 01/02/2026 e o substituto `/dadosabertos/votacao`.
- O coletor usa o endpoint novo, com uma requisição cobrindo ontem e hoje. Não usa a lista nominal de votos nem o campo `resultadoVotacao`, que vem só como uma letra sem significado documentado.

## D-020 · Futebol: uma requisição, filtro local por Brasília (Etapa 4, 2026-11-10)
- **Fonte:** football-data.org v4. Plano gratuito com 10 requisições/minuto; ao passar do limite, a API responde **HTTP 429** e não cobra. O cadastro não pede dados de pagamento.
- **Credencial:** o token vai no cabeçalho `X-Auth-Token`, nunca na URL, e está na `Config` como `SecretStr` (Redator e guarda de dados pessoais).
- **Requisição:** uma só, com `competitions=` das 10 (D-012), de anteontem até depois de amanhã **em UTC**. "Ontem" e "hoje" são decididos localmente pela data de Brasília: um jogo às 21:30 de ontem é 00:30 de hoje em UTC, e um às 22:00 de hoje é 01:00 de amanhã.
- **Confirmado na API real**, porque a documentação era ambígua:
  - `competitions=` funciona: a API devolve os filtros aplicados;
  - **o `dateTo` é exclusivo**: com `dateFrom = dateTo` vieram 0 jogos, e a primeira versão do coletor perderia jogos noturnos de hoje.
- **Dado estruturado:** `Partida` nunca passa pelo LLM. Placar só para jogo encerrado (`FINISHED`/`AWARDED`). Sem placar nunca vira "0 x 0".

## D-021 · Estado na branch `estado`, só com hashes e datas (Etapa 5, 2026-11-11)
- **Contexto:** o GitHub Actions não guarda arquivos entre execuções.
- **Alternativas:**
  - arquivo na `main`: um commit por dia no histórico do portfólio;
  - cache do Actions: pode ser apagado, e as notícias repetiriam;
  - **branch separada**.
- **Escolha:** um JSON (`enviados.json`) numa branch `estado`, atualizado pelo workflow na Etapa 8. O push diário também conta como atividade e evita que o cron seja desativado após 60 dias. Localmente, o arquivo fica em `.estado/enviados.json`, ignorado pelo Git.
- **Privacidade:** o arquivo guarda **só hashes** (do link canônico e do título normalizado) e datas, nunca título nem link. Um título municipal revelaria a cidade (D-009). Há um teste para isso.
- **Retenção:** 30 dias. Registros mais antigos são podados.
- **Quando grava:** a edição **não** grava o estado. Os itens só viram "enviados" depois de um envio bem-sucedido (Etapa 7).
- **Revisão (16/12, D-046):** para o resumo de domingo, o estado passa a guardar também título, link, fonte, seção e data das notícias **públicas** entregues (IA, Computadores, Tecnologia, Brasil, Estado de SP e Economia), por 14 dias. A seção Cidades **nunca** é guardada: a branch `estado` é pública, e os títulos municipais revelariam onde o dono mora (D-009). Ofertas, Alerta e Futebol também ficam de fora.

## D-022 · 3 itens por seção (Etapa 5; revisa a D-013)
- **Contexto:** com o corte observado no CallMeBot (~767 caracteres) e o link completo em cada item, cabem 2 a 3 itens por mensagem.
- **Escolha:** até 3 itens por seção, escolhidos em **rodízio entre as fontes**, do mais recente para o mais antigo.
- **Na prática (11/11):** 21 itens em 12 mensagens, todas abaixo de 700 caracteres.

## D-023 · Limite provisório de 700 caracteres por mensagem (Etapa 5)
- **Escolha:** `LIMITE_MENSAGEM = 700`, abaixo dos 767 observados. O número da parte (`(3/12) `) entra no cálculo.
- **Regras da divisão:** um item nunca é partido e um título de seção nunca fica sozinho no fim de uma mensagem. Um item maior que o limite perde o texto do resumo; se ainda assim não couber, é quebrado em linhas.
- **Revisão:** o valor final sai do fim da semana de teste do CallMeBot.

## D-024 · Deduplicação por link ou título normalizado (Etapa 5)
- **Escolha:** um item repete outro se tem o mesmo id (link sem rastreadores) **ou** o mesmo título depois de normalizado (minúsculas, sem acentos, sem pontuação). A comparação vale dentro da edição e contra o estado. Fica a primeira ocorrência, na ordem das fontes.
- **Limite consciente:** títulos só parecidos continuam como itens separados. Comparação aproximada poderia juntar notícias diferentes.

## D-025 · Gemini por HTTP direto, sem SDK (Etapa 6, 2026-11-11)
- **Alternativas:** SDK oficial `google-genai` (absorve mudanças da API, aceita Pydantic) ou HTTP direto.
- **Escolha:** HTTP direto com httpx na **Interactions API** (`POST /v1beta/interactions`, cabeçalho `Api-Revision: 2026-05-20`). A chave vai em `x-goog-api-key`, nunca na URL. Segue o mesmo padrão do projeto: `MockTransport` nos testes e `Redator` nos logs.
- **Aprendido na sondagem real (2 requisições):** o `output_text` citado na documentação é uma conveniência do SDK e não existe no JSON cru. O texto vem em `steps[type="model_output"].content[type="text"].text`. Há também um passo `thought`, sem texto, que é ignorado.
- **Cota do projeto `jornal-das-seis`** (nível gratuito, lida no painel do AI Studio em 11/11): `gemini-3.5-flash-lite` com **15 RPM, 250 mil TPM e 500 RPD**. Usamos 1 requisição por edição.

## D-026 · Filtro de promoções (Etapa 6)
- **Regra:** "cupom" no título basta; fora isso, precisa de palavra de promoção (promoção, oferta, desconto) **e** do nome de uma loja (Amazon, Mercado Livre, Nuuvem…). Só a palavra de promoção derrubaria notícias legítimas, como "Governo anuncia desconto na conta de luz".
- **Onde:** depois da deduplicação e **antes** da seleção, para a promoção não ocupar vaga da seção.

## D-027 · Resumo de até 150 caracteres (Etapa 6)
- Uma frase. É configurável (`LIMITE_RESUMO`), e você pode aumentar nas próximas etapas.

## D-028 · Gemini no plano gratuito e garantias de fidelidade (Etapa 6)
- **Termos aceitos:** 18+ e uso do conteúdo enviado pelo Google no plano gratuito. Por isso só enviamos notícias públicas e só itens do modo "resumo" (D-010).
- **Garantias:**
  1. **prompt restritivo** (`src/jornal_das_seis/prompts/resumo_v1.md`): só o texto dado, sem fatos novos, `null` se o texto não bastar;
  2. **saída estruturada**: JSON Schema na API **e** validação de novo com Pydantic;
  3. **checagens locais** (`fidelidade.py`): todo número e todo nome próprio do resumo precisam estar na fonte, e o tamanho fica ≤ limite. Reprovado volta ao trecho "(sem resumo)";
  4. **nada derruba a edição**: 429, erro, timeout e resposta inválida viram "sem resumo", com o motivo registrado.
- **Avaliação na amostra fixa** (`avaliacao/amostra_v1.json`, 10 notícias da Agência Brasil): 10/10 nas checagens automáticas. A revisão por subagente classificou 9 como ok e 1 como exagero leve: a fonte diz "até 120 dias" e o resumo, como o título da fonte, diz "120 dias". Relatório em `docs/avaliacao.md`.
- **Caso real em 11/11:** na edição, o modelo escreveu "Residæncia" (caractere corrompido) no lugar de "Residência". A checagem de nomes reprovou e o item saiu "(sem resumo)", sem erro na edição.
- **Limite conhecido:** as checagens não pegam paráfrase errada nem número por extenso. Para isso existe o subagente `revisor-fidelidade` (`.claude/agents/`).

## D-029 · Reserva: a edição inteira vai para o próximo canal, com aviso (Etapa 7, 2026-11-12)
- **Contexto:** o WhatsApp pode falhar no meio da edição.
- **Escolha:** na primeira parte que falhar, a edição **inteira** vai pelo Telegram, com o aviso "⚠️ WhatsApp falhou na parte N/T (motivo). Edição completa abaixo." Se o Telegram também falhar, tudo vai por e-mail, com o aviso dos dois canais. Se os três falharem, o comando sai com erro e, no Actions, o GitHub manda o e-mail de falha.
- **Trade-off:** as partes que já tinham chegado ao WhatsApp se repetem no Telegram. A vantagem é ter a edição completa num lugar só.
- **Sobre HTTP 200:** ele não prova entrega completa (o corte fixo em 767 caracteres). A defesa é nunca enviar acima do limite: `dividir_mensagens` é obrigatório para todo canal.

## D-030 · E-mail pelo Gmail SMTP com senha de app (Etapa 7)
- `smtplib.SMTP_SSL("smtp.gmail.com", 465)`, de você para você. Exige verificação em duas etapas (support.google.com/mail/answer/185833).
- Remetente, destino e senha são `SecretStr`: o e-mail é dado pessoal. Erros saem só com o tipo, porque servidores SMTP costumam ecoar o endereço.

## D-031 · Intervalos entre mensagens (Etapa 7)
- **WhatsApp: 10 s**, provisório até o teste de taxa (dias 6 e 7 do CallMeBot).
- **Telegram: 1 s**, que é o que a documentação recomenda para o mesmo chat.

## D-032 · Telegram em HTML e no limite de 4.096 (Etapa 7)
- `para_html`: escapa `& < >` (exigência do `parse_mode=HTML`) e converte `*negrito*` e `_itálico_`. Itálico só fora de palavras, para um `a_b_c` num link não virar tag.
- A mesma edição (blocos) é redividida no limite de cada canal: 700 no WhatsApp, 4.096 no Telegram, uma mensagem no e-mail.

## Regra de segurança · `enviar` só envia com `--confirmar` (Etapa 7)
- Sem `--confirmar`, o comando mostra quantas mensagens cada canal receberia e não envia nada.
- O estado só é gravado depois que algum canal entregou a edição inteira (`entregar_e_registrar`).

## Revisão da D-031 e ajustes após a 1ª edição real (Etapa 7, 2026-11-12)
- **O que aconteceu:** na primeira entrega real, o WhatsApp aceitou 7 mensagens com 10 s de intervalo, e a **8ª recebeu HTTP 403** (~70 s após o início). A reserva funcionou: a edição inteira foi pelo Telegram em 2 mensagens, com o aviso, e o estado foi gravado. As 7 partes do WhatsApp chegaram inteiras (nenhuma acima de 700).
- **Hipótese:** limite de taxa ou anti-spam do CallMeBot. A causa **não foi confirmada**; os dias 6 e 7 do teste e as próximas edições vão dizer.
- **Decisão:** intervalo do WhatsApp de **30 s** (9 mensagens ≈ 4 min). Continua provisório.
- **IPCA:** séries mensais (`mensal = true` na fonte) mostram o mês de referência (`set/2026`). Com `01/09/2026`, o IPCA de setembro (0,82%) parecia contradizer a notícia do IPCA de outubro (0,14%) na mesma edição.
- **Resumo repetido:** se o resumo do LLM é quase igual ao título (normalizado; contido no título ou com similaridade ≥ 0,85), ele é omitido e o item sai só com título e link. Economiza espaço e, portanto, mensagens.

## D-033 · 403 do CallMeBot: esperar e reenviar antes da reserva (2026-11-13)
> **Substituída pela D-036 (18/11):** o 403 era conteúdo barrado, e reenviar o mesmo texto não adianta.
- **Dados reais:**
  - 12/11: 7 mensagens aceitas com 10 s de intervalo, e a 8ª recebeu 403.
  - 13/11: com 30 s de intervalo, 6 aceitas (mais 1 teste minutos antes), e a 7ª recebeu 403.
  - **1,5 min depois do 403**, uma mensagem de teste foi aceita ("Message queued").
- **Leitura:** um **freio curto contra rajadas**, não um teto diário. Com 3 episódios, o número exato de mensagens e a janela **não estão determinados**; não inventamos uma regra que os dados não sustentam.
- **Escolha:** no 403 (ou 429), a entrega espera **2 min** e reenvia a **mesma parte**, até **2 vezes**. Se ainda assim falhar, a edição inteira vai para o Telegram (D-029). Outros erros não são reenviados.
- **Custo:** no pior caso, mais 4 min por parte bloqueada. Uma edição de ~8 partes cabe na janela das 06:00.
- **Resultado em 14/11:** **não bastou.** A parte 7/9 levou 403 três vezes (na hora, 2 min e 4 min depois), e a edição foi pelo Telegram. As partes 3 a 6 chegaram juntas às 08:05, sinal de que o CallMeBot enfileira as mensagens (detalhes em `docs/callmebot-teste.md`). O reenvio continua como rede de segurança.
- **Experimento em curso:** envio espaçado, com 5 min entre as partes do WhatsApp (`--intervalo-whatsapp 300`). O padrão segue em 30 s até o resultado; a decisão vira a D-035.
- **Resultado em 15/11:** com 5 min entre as partes, o WhatsApp aceitou só 4 de 6 e deu 403 na 5/6 (e nos 2 reenvios). Espaçar não evitou o bloqueio. Próximo teste: 10 min, gravando o corpo do 403 com `--diagnostico`. A ordem de reserva continua WhatsApp → Telegram → e-mail (decisão do dono).
- **Resultado em 16/11:** com 10 min, 7 aceitas e 403 na 8/10. O corpo do 403 é uma página genérica do Apache, sem motivo. O reenvio continua como rede de segurança; a solução é a D-035.

## D-034 · Filtro de promoções ampliado (2026-11-13)
- **Casos reais que passaram:** "Jogos de Luta… em oferta de Black Friday" (sem loja) e "Black November: Notebook… despenca 46% na Amazon" (sem palavra de promoção; link na seção `/achados/` do Tecnoblog).
- **Novas regras:** as expressões "em oferta" e "em promoção" (**só no singular**: "golpes em promoções falsas", do Procon, é notícia) e links em seções de ofertas (`/achados/`, `/ofertas/`, `/promocoes/`, `/deals/`, `/cupons/`).
- **Fora de propósito:** "Black Friday" sozinho e "despenca X%" sozinho derrubariam notícias legítimas ("Ações da Amazon despencam 10%").

## D-035 · WhatsApp com edição compacta (até 3 partes) e Telegram sempre com a completa (2026-11-16)
> **Substituída pela D-036 (18/11):** não havia limite de quantidade, então a compacta foi removida.
- **Dados:** em 5 edições reais (12 a 16/11), o CallMeBot aceitou 7, 7, 6, 4 e 7 mensagens e depois recusou com HTTP 403, com intervalos de 10 s a 10 min. O corpo do 403 não diz o motivo (página genérica do servidor). Detalhes em `docs/callmebot-teste.md`.
- **Escolha do dono:**
  - O **WhatsApp** recebe uma **edição compacta**, de no máximo 3 partes de 700 caracteres, abaixo do menor número aceito (4).
    - Cada notícia sai com título e link. Os resumos ficam na completa.
    - As notícias entram em rodízio por seção: a 1ª de cada seção, depois a 2ª, depois a 3ª. Indicadores e futebol ficam sempre.
    - O rodapé diz quantas notícias de cada seção ficaram só no Telegram.
  - O **Telegram** recebe **sempre** a edição completa: sem aviso quando o WhatsApp deu certo, com o aviso da D-029 quando falhou.
  - O **e-mail** só entra se o Telegram falhar.
- **Ordem de reserva:** continua WhatsApp → Telegram → e-mail. Isto **substitui** a parte da D-029 em que o Telegram só recebia quando o WhatsApp falhava.
- **Estado:**
  - a completa chegou (Telegram ou e-mail): todos os itens são registrados;
  - só a compacta chegou: só os itens dela são registrados, e o resto volta no dia seguinte;
  - nada chegou: nada é registrado.
- **Trade-off:** o WhatsApp deixa de ter a edição inteira nos dias com muitas notícias. O dono vê ali o que ficou de fora e lê o resto no Telegram.
- **Gemini:** o log do resumo passa a trazer o motivo da falha (ex.: "cota esgotada (HTTP 429)"). Em 16/11, a falha ficou sem explicação porque o motivo era guardado mas não registrado.

## D-036 · O 403 era o texto "R$ (": edição completa de volta no WhatsApp (2026-11-18)
- **Dados:** sondas reais de 18/11 (detalhes em `docs/callmebot-teste.md`). `R$ (17)` levou 403, `R$ 5,79 (17/11/2026)` passou, e o resto da edição passou.
- **Causa:** a linha do dólar (`5,79 R$ (17/11/2026)`) caía no filtro de segurança do servidor do CallMeBot. Não há limite de quantidade de mensagens.
- **Escolhas do dono:**
  - **Formato:** o dólar sai como `R$ 5,79 (17/11/2026)`, com a moeda antes do valor.
  - **Proteção no canal do WhatsApp:** `$` seguido de `(` ou `{` vira `$ – (` (ou `$ – {`), para títulos de notícia com esse padrão. O texto só muda nesse caso.
  - **403 no WhatsApp = conteúdo barrado:**
    - não há reenvio;
    - a parte é **pulada** e as seguintes continuam;
    - o Telegram recebe a edição completa com o aviso de qual parte faltou;
    - se todas as partes forem recusadas, a reserva funciona como na D-029.
  - **Outros erros do WhatsApp** (rede, outro status) param o envio e acionam a reserva, como antes.
  - **Telegram:** em erro de rede, espera 5 s e tenta mais 1 vez antes de passar para o e-mail.
  - **O WhatsApp volta a receber a edição completa.** O Telegram volta a ser só reserva (D-029), e a compacta (D-035) foi removida.
  - **Estado:** registra todos os itens sempre que algo chegou, inclusive quando só o WhatsApp chegou, com partes puladas. O texto barrado seria barrado de novo amanhã.
  - **Diagnóstico:** `--diagnostico` grava também o texto recusado, redigido e só no arquivo local, para achar o próximo padrão barrado sem novas sondas.
- **Ordem de reserva:** continua WhatsApp → Telegram → e-mail.
- **Intervalo:** continua 30 s (D-031). Agora é só prudência, não a defesa contra o 403.
- **Complemento (18/11, sonda 11):**
  - o CallMeBot também **apaga** o apóstrofo e as aspas retos. A proteção do canal troca `'` por `’` e `"x"` por `“x”`;
  - os links ficam intactos, porque trocar um caractere dentro de uma URL quebraria o link;
  - a validação real foi às 10:28: a edição completa, com 8 partes, chegou inteira no WhatsApp.

## D-037 · Workflow agendado: pronto até as 06:00, com execução de reserva (Etapa 8, 2026-11-18)
- **Fatos verificados na documentação oficial do GitHub (18/11):**
  - O evento `schedule` "pode atrasar em períodos de alta carga" e, com carga alta o bastante, execuções "podem ser descartadas". **Não há número para o atraso.**
  - O cron aceita `timezone` com um nome IANA (`America/Sao_Paulo`), só roda na branch padrão e tem intervalo mínimo de 5 min.
  - **Custo:** no plano Free, um repositório privado tem US$ 12 de uso incluído por mês. O runner Linux de 2 núcleos custa US$ 0,006/min, ou ~2.000 min. **Sem forma de pagamento, o uso é bloqueado quando a cota acaba** (nada é cobrado). Em repositório público, o runner padrão é gratuito.
- **Duração medida:** o envio levou 250 s em 18/11. Com a preparação do job, fica em ~5 min, ou ~180 min/mês.
- **Escolhas do dono:**
  - a edição fica **pronta até as 06:00**, sem espera ociosa, porque esperar também conta como minuto do Actions;
  - o workflow roda às **05:15**, com uma **execução de reserva às 05:45**. Os dois horários ficam fora do :00 e do :30, que são mais carregados.
- **Uma edição por dia:** o estado ganhou `ultima_edicao` (data de Brasília). A reserva roda com `--uma-por-dia` e termina sem coletar nada se a edição do dia já saiu. Um `concurrency` sem cancelamento impede que as duas execuções rodem ao mesmo tempo.
- **Log público:** com `--publico`, uma fonte privada que falha aparece no log só como "cidade N". O texto da edição, que só o dono recebe, continua com o nome real. Não há `--diagnostico` no Actions, porque o texto recusado ficaria no runner.
- **Estado:** fica na branch órfã `estado` (D-021). O passo de gravação só roda se o envio terminou com sucesso. O autor do commit é `github-actions[bot]`.
- **Medição:** o log registra o atraso de início (`--agendado-para`) e a hora da entrega. Os 14 dias vão para `docs/entrega-agendada.md`. Se os atrasos estourarem as 06:00, a alternativa é um disparo externo do `workflow_dispatch`, que exige guardar um token num terceiro.
- **Revisão (19/11): cron em UTC.**
  - Com `timezone: America/Sao_Paulo`, **nenhuma** execução agendada rodou em 19/11: a API registrava 0 execuções do evento `schedule`. A sintaxe conferia com a documentação oficial.
  - A causa não foi confirmada. As suspeitas são o push forçado da reescrita do histórico em 18/11 e o recurso de fuso ser recente.
  - **Correção:** passamos a usar `15 8 * * *` e `45 8 * * *` em UTC. O Brasil não tem horário de verão desde 2019, então são sempre 05:15 e 05:45 em Brasília.
  - A medição do atraso usa um mapa explícito do cron para o horário de Brasília.
- **Risco aceito:** se o envio der certo e o push do estado falhar, a reserva e o dia seguinte reenviam as mesmas notícias. O log mostra a falha do passo "Gravar o estado".
- **Revisão (02/12): reserva de ontem que roda depois da meia-noite.** A reserva das 06:00 de 01/12 começou com ~21 h de atraso, às 03:21 de 02/12. O `--uma-por-dia` só olha a data, viu que a edição de 02/12 não tinha saído e a enviou às 03:21 (log: "atraso de início: -159 min").
  - **Regra:** com `--agendado-para`, começar mais de **30 min antes** do horário agendado de hoje só acontece com uma execução atrasada do dia anterior. Ela registra "execução atrasada do dia anterior; nada a fazer" e não coleta nem envia.
  - O disparo das 05:50 e as reservas que rodam depois das 06:00, mesmo com horas de atraso, não mudam. Execuções manuais não passam `--agendado-para`.
  - **Limite conhecido:** uma reserva de ontem que comece entre 05:20 e 05:50 ainda pode sair até 30 min antes do horário principal.

## D-038 · HTTP 210 do CallMeBot é "na fila" e proteção do `’Or (` (Etapa 8, 2026-11-18/19)
- **Dados:** sondas de 18/11, às 16:35. As 7 sondas que voltaram com 210 só chegaram em 19/11, às 09:53, junto com a parte 1/9 da edição. Detalhes em `docs/callmebot-teste.md`.
- **HTTP 210:** o próprio corpo da resposta diz que a mensagem entrou na fila. Até 16 mensagens a cada 240 min saem na hora; acima disso, entram na fila e são agrupadas.
  - **Fato observado:** as mensagens da fila só chegaram ~17 h depois, quando mandamos a mensagem seguinte. É um caso só, e o CallMeBot não documenta isso.
  - **Escolha do dono:**
    - o canal trata 200 e 210 como aceitos (`ResultadoEnvio.na_fila`), e o WhatsApp continua mandando as partes seguintes;
    - se alguma parte ficou na fila, **o Telegram também recebe a edição completa**, com o aviso "WhatsApp: a parte X/N ficou na fila do CallMeBot (HTTP 210) e pode chegar atrasada";
    - se as reservas falharem, conta como entrega parcial do WhatsApp, e o estado registra tudo.
  - Os outros status continuam como antes: 403 pula a parte (D-036), e o resto interrompe o canal.
  - **Na prática:** uma edição tem ~9 partes por dia, abaixo de 16 a cada 4 h. O 210 só deve aparecer se houver testes manuais perto da edição.
- **`’Or (`:** como as sondas da fila passaram pelo filtro, elas também valem como teste de conteúdo.
  - **Barrados:** `D’Or (x)` e `D’Or – (x)`.
  - **Passam:** `D’Or [x]`, `D’Or, que (x)`, `D’Ar (x)`, `O’Neil or (x)` e `Or (x)`.
  - **Escolha:** no canal do WhatsApp, fora dos links, `’Or (X)` vira `’Or [X]`, como em `Rede D’Or [RDOR3] sobe`, que é a forma testada. Não diferencia maiúsculas. "and" não foi testado e entra por precaução.
  - **Hipótese (não confirmada):** o filtro lê `’Or (` como `'or (`, um padrão de injeção de SQL.

## D-039 · Futebol: links de "onde assistir" em vez de canal e narrador (Etapa 8, 2026-11-18)
- **Pedido do dono:** o canal brasileiro (TV ou YouTube) e a equipe de transmissão de cada jogo.
- **Pesquisa** (`docs/pesquisa-transmissao-futebol.md`, numa sessão separada):
  - **Equipe de transmissão:** não existe em formato estruturado em nenhuma fonte.
  - **Canal:** nenhuma fonte é ao mesmo tempo gratuita e permitida.
    - Os termos da Globo proíbem meios automatizados e coleta de dados.
    - A ESPN Brasil não tem grade oficial, e os termos da Disney proíbem scraper.
    - O Futebol na TV proíbe reprodução.
    - A TheSportsDB só entrega o dado completo no plano pago, o que viola a regra de custo zero.
- **Escolha do dono:** quando há jogo hoje, o fim da seção Futebol traz dois links fixos, testados com HTTP 200:
  - a agenda do ge (`https://ge.globo.com/agenda/`), que mostra o canal de cada jogo de todas as emissoras;
  - as lives da Cazé TV (`https://www.youtube.com/@CazeTV/streams`).
  - Um link não é coleta nem reprodução, e não custa nada.
- **Formato:** só o rótulo vai em itálico, para o WhatsApp não colar o `_` na URL.
- **Futuro:** a Cazé TV pode ser buscada pela YouTube Data API, que é gratuita, recusa quando a cota acaba e tem `search.list` com `eventType=upcoming`. Isso exige uma chave criada pelo dono, uma política de privacidade e identificar o jogo pelo título da live, o que é frágil. Fica para depois da medição da Etapa 8, com plano próprio.

## D-040 · Disparo externo às 05:30 pelo cron-job.org; crons do GitHub viram reserva (Etapa 8, 2026-11-21)
- **Fato (20/11):** a primeira execução agendada em UTC (`15 8 * * *`, 05:15) **começou às 14:00**, com 8h45 de atraso. A reserva das 05:45 começou às 14:19 e terminou com "edição de hoje já entregue".
  - A documentação do GitHub só diz que o `schedule` "pode atrasar" em alta carga, sem dizer quanto.
  - Os 3 disparos manuais (`workflow_dispatch`, em 18 e 19/11) começaram no mesmo segundo em que foram pedidos.
- **Escolha do dono:** o **cron-job.org** chama o `workflow_dispatch` todo dia às **05:30** de Brasília. Os crons do GitHub continuam como reserva, e o `--uma-por-dia` impede uma segunda edição.
- **Fatos verificados na documentação oficial (21/11):**
  - **cron-job.org:**
    - "Absolutely free", financiado por doações. A página não fala em cartão nem em plano pago.
    - POST com cabeçalhos e corpo livres. O agendamento tem `timezone`.
    - Timeout de 30 s. O job é desativado depois de 25 falhas.
    - **Não promete pontualidade.**
  - **GitHub:** o endpoint é `POST /repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches` (`ref` e `inputs`). O token fine-grained precisa da permissão **"Actions": write**.
- **No workflow:** o input opcional `agendado` (`HH:MM`) entra só via `env` e só é usado se casar com `HH:MM`. O valor nunca é interpolado no script, para evitar injeção de comando. Ele serve apenas para medir o atraso do disparo externo.
- **Token:** fica guardado no cron-job.org, que é um terceiro.
  - Tem acesso só a este repositório e só à permissão Actions (escrita), com validade de 90 dias.
  - Se vazar, permite disparar, cancelar ou apagar execuções. Não permite ler o código nem os segredos.
  - Para revogar, basta apagar o token no GitHub.
- **Se o cron-job.org falhar ou atrasar,** ou o token vencer: os crons do GitHub entregam mais tarde, e o cron-job.org avisa a falha por e-mail.
- **Revisão (27/11): disparo às 05:50.** Desde 25/11 a edição vai pelo Telegram (D-043) e leva menos de 1 min (26/11: 31 s; 27/11: 41 s), então chegava por volta de 05:31.
  - **Escolha do dono:** o cron-job.org dispara às **05:50** (corpo `{"ref":"main","inputs":{"agendado":"05:50"}}`). A edição chega por volta de 05:51, com ~9 min de folga para a nova tentativa do Gemini (30 s) e a reserva do Telegram para o e-mail.
  - **Alternativas descartadas:** 05:57 (qualquer atraso passa das 06:00); disparar às 05:30 e esperar até 06:00 (a espera ociosa que o dono já tinha descartado na D-037).
  - **As reservas do GitHub vão para depois do principal:** `0 9` e `20 9` UTC, 06:00 e 06:20 em Brasília. Antes estavam às 05:15 e 05:45: se rodassem na hora certa, a edição sairia antes do disparo principal.

## D-041 · Limite de 640 por mensagem e nova tentativa no Gemini (Etapa 8, 2026-11-21)
- **Dados (21/11, primeira edição pelo disparo externo):** começou às 05:30 em ponto e chegou entre 05:32 e 05:39, com 16 partes.
  - **CallMeBot:** acrescentou um aviso próprio ("I need your support" e um link do callmebot.com) a 3 partes. Na parte 15/16, o aviso foi cortado no limite de 768 caracteres. O nosso texto chegou inteiro, mas uma parte mais longa poderia perder o final.
  - **Gemini:** respondeu HTTP 503 (sobrecarga) na única requisição. As 10 notícias saíram sem resumo, o que também deixou a edição mais longa.
- **Escolha do dono:**
  - **Limite:** cai de 700 para **640** caracteres por mensagem. Revisa a D-023 e vale para o WhatsApp, a prévia e o comando `edicao`. Sobram ~128 caracteres até o corte de 768, para o aviso (~60) e para os emojis. O custo é cerca de 1 parte a mais em dias cheios.
  - **Gemini:** **1 nova tentativa depois de 30 s** para erro temporário (HTTP 500, 502, 503, 504 ou falha de rede). Não vale para 429 (cota esgotada). Se a nova tentativa também falhar, a edição sai "(sem resumo)", como antes. Cada nova tentativa conta como mais 1 requisição, dentro da cota gratuita.
- **Fora do escopo, por escolha do dono:** encurtar o futebol nos fins de semana. Em 21/11 foram 43 jogos em 4 partes.
- **Privacidade:** o link e o número que o CallMeBot inclui no aviso não entram em nenhum arquivo nem log nosso. O aviso só aparece no WhatsApp.

## D-042 · Seção "Ofertas" só com promoções válidas no Brasil (Etapa 8, 2026-11-22)
- **Caso real (22/11):** passou a oferta estrangeira "Alienware … drops to $1,899 in Amazon Black Friday offer … deals". O filtro da D-026/D-034 não reconhecia ofertas em inglês sem o padrão "$N off".
- **Escolha do dono:** promoção válida no Brasil fica e estrangeira sai. Isso **revisa a D-026 e a D-034**, que tiravam toda promoção.
- **Onde a promoção brasileira aparece:** numa seção **"Ofertas (válidas no Brasil)"**, antes do Futebol.
  - No máximo 3 itens, porque a seleção já limita a 3 por seção.
  - Só título e link: o item vira modo "titulo" e nunca vai ao Gemini (D-010).
  - Assim ela não ocupa vaga das notícias da seção de origem.
- **Critério (`filtros.classificar_promocao`):**
  - **É promoção:** as regras de antes, mais duas novas:
    - sinal em inglês ("deal(s)", "offer", "drops to", "sale", "save", "off") junto com preço estrangeiro ou loja;
    - preço em R$ junto com loja.
  - **Estrangeira:** preço em `$`, `US$`, `£` ou `€` (o `R$` não conta), "$N off" ou "N% off", sinal em inglês ou link em seção de ofertas de site estrangeiro (`deals`, `gift-guides-seasonal-sales`). **Sai.**
  - **Válida no Brasil:** não é estrangeira e tem preço em R$ **ou** cita loja que vende no Brasil (Amazon, Mercado Livre, Shopee, AliExpress, Magalu, KaBuM, Nuuvem, Steam, Americanas, Casas Bahia). **Vai para Ofertas.**
  - **Sem sinal** (nem preço nem loja): **sai**, como antes.
- **Notícia sobre preço continua notícia:** "Governo anuncia desconto na conta de luz", "Mega-Sena … R$ 45 milhões", "Ações da Amazon despencam 10%".
- **Revisão:** se uma oferta estrangeira passar, ou uma brasileira sumir, o caso real vira teste e a regra é ajustada.
- **Revisão (23/11):** passou a oferta estrangeira "Corsair’s tiny Xeneon Edge … discounted by $50", do Tom's Hardware.
  - Novos sinais em inglês: "discount(s/ed)", "price cut", "lowest price" e "cheapest". Eles continuam valendo só com preço estrangeiro ou loja.
  - Um preço em USD no link (`usd50`, como o Tom's Hardware escreve "$50") também conta como preço estrangeiro.
  - Notícias como "AMD discontinues…", "Nvidia stock drops 5%…" e um link com `usd50-million` sem sinal de oferta continuam notícias.
- **Revisão (24/11):** passou "Grab a TP-Link tri-band Wi-Fi 7 router for less than $90", também do Tom's Hardware.
  - "grab" e "snag" viram sinais em inglês, e um desconto no link (`55-percent-off`, `usd20-off`) também conta como sinal. Continuam valendo só com preço estrangeiro ou loja.
  - "less than" e "under" ficaram de fora de propósito: derrubariam notícias como "valued at less than $1 billion".
  - "Hackers grab data…" (sem preço) continua notícia.
- **Revisão (25/11):** passou "Here are the best OLED gaming monitor deals you can snag for Black Friday 2026", com link `…up-to-39-percent-off`, sem preço nem loja.
  - Sinal de oferta em inglês no título **e** desconto no link, juntos, bastam para ser estrangeira.
  - "Nvidia deals with export rules…" (sinal no título, link sem desconto) continua notícia.
- **Revisão (27/11):** "Best Black Friday Gaming PC Deals live" (Tom's Hardware) passou como notícia, e "AO VIVO | As melhores ofertas da Black Friday 2026" (Adrenaline) ficou em Computadores.
  - "Black Friday" (ou "Black Week") com um sinal de oferta em inglês no título é **estrangeira** e sai.
  - **Escolha do dono:** "oferta(s) da/de/do/na/no Black Friday" em português vale como **válida no Brasil**, mesmo sem preço nem loja, e vai para Ofertas. Isso muda o "sem sinal sai" para esse caso: "Jogos de Luta para PlayStation em oferta de Black Friday", que saía desde 13/11, agora vai para Ofertas.
  - Continuam notícias: "Procon alerta para golpes em promoções falsas na Black Friday", "Black Friday deve movimentar R$ 5 bilhões, diz CNC" e "Retailers report record Black Friday sales" ("sales" no plural não é sinal).
- **Revisão (29/11):** passaram "This Lenovo LOQ notebook… is just $799 this Black Friday" (28/11) e "Best Cyber Monday Gaming PC Deals live" (29/11), os dois do Tom's Hardware.
  - "Cyber Monday" passa a contar como "Black Friday", tanto em inglês (estrangeira) quanto em "oferta(s) na Cyber Monday" (brasileira).
  - Com uma dessas datas no título, um **preço de produto** em moeda estrangeira já basta para ser estrangeira, sem palavra de oferta.
  - "drops by" entra nos sinais em inglês (visto na prévia de 29/11: "desktop drops by $2,400").
  - Valor de mercado não é preço de produto: "Black Friday online sales hit $11.8 billion, says Adobe" e "$13 bn" continuam notícias (o número inteiro é lido antes de checar "billion/million/bn/mn").
- **Revisão (01/12):** passou "Best USB charger and power bank deals 2026" (Tom's Hardware), sem preço, loja, data de oferta nem desconto no link.
  - Título em inglês que começa com "Best" (ou "The best") e tem "deal(s)" é lista de ofertas estrangeira e sai.
  - "Best Buy reports record quarterly earnings" (sem "deals") continua notícia; título em português não começa com "Best".

## D-043 · WhatsApp sem cota: "Message not sent" leva a edição ao Telegram (Etapa 8, 2026-11-25)
- **Fato (25/11):** o contador do CallMeBot ("You have N messages left", que apareceu em 23/11) chegou a 0.
  - O CallMeBot respondeu **HTTP 200** às 13 partes, mas só a parte 1 chegou.
  - O código considerou a edição entregue e não tentou o Telegram. As reservas das 05:15 e 05:45 pularam por "já entregue".
  - O dono recebeu a edição só às 16:22, num reenvio manual pelo Telegram.
- **Sonda (25/11, rodada pelo dono):** 1 mensagem com o contador em 0. Resposta HTTP 200, e o corpo termina com "**Message not sent**", depois de "You have 0 messages left" e de um convite para assinar ("subscribe … to continue using CallMeBot").
- **Escolha do dono:** o WhatsApp continua como canal principal; quando as mensagens não chegam, o Telegram recebe a edição completa.
- **No código:** `canais/callmebot.py` procura "Message not sent" no corpo de um 200/210 e, se achar, gera `ErroDeEnvio` sem status.
  - A entrega trata isso como falha comum (não é conteúdo barrado, D-036): o WhatsApp para, e o Telegram recebe a edição completa com o aviso "WhatsApp falhou na parte X/N (whatsapp: sem cota no CallMeBot …)".
  - "You have 0 messages left" sozinho **não** é falha: a última mensagem da cota chega com esse aviso.
  - O corpo continua fora da mensagem de erro e dos logs, porque repete o telefone.
- **Limite:** o CallMeBot não confirma entrega. Se um dia ele deixar de entregar sem escrever "Message not sent", a falha volta a ser silenciosa.
- **Custo zero:** a cota é um total e o próprio CallMeBot convida a assinar para continuar. Assinar não é opção (regra de custo zero); enquanto a cota não voltar, a edição chega pelo Telegram.

## D-044 · Publicação por um repositório novo (Etapa 9, 2026-12-04)
- **Contexto:**
  - O histórico da `main` já foi reescrito (D-008 e D-009): autor `PedroRicci12`, sem a lista de cidades. A varredura de 04/12 (`guarda_dados_pessoais.py --historico`) não encontrou nada.
  - O GitHub, porém, guarda os commits antigos nas refs dos PRs (`refs/pull/N`), que o dono não consegue apagar. Tornar o repositório atual público exporia esses commits.
- **Alternativas:**
  - tornar o atual público (expõe as refs antigas);
  - publicar um repositório novo com um commit só (seguro, mas perde a evolução etapa por etapa);
  - publicar um repositório novo com o histórico já limpo da `main`.
- **Escolha do dono:**
  - repositório novo, público, com o nome `jornal-das-seis` e os commits da `main` + a branch `estado`, que só guarda hashes e datas;
  - o atual é renomeado para `jornal-das-seis-privado`, fica privado e é **arquivado**. Arquivado, ele não roda workflows, então as reservas antigas não mandam uma segunda edição;
  - os PRs, as branches `etapa-*` e os logs antigos do Actions ficam só no privado.
- **Depois da publicação, o trabalho continua no público:** a pasta local aponta para ele (`origin`), e os hooks e o CI (gitleaks) continuam valendo para cada commit novo.
- **Ordem:** criar o novo como privado, cadastrar os secrets, incluir o repositório no token do cron-job.org (a URL não muda, porque o nome é o mesmo), arquivar o antigo e esperar a edição do dia seguinte pelo novo. Só então torná-lo público.
- **Cuidado:** em repositório público, o GitHub desativa o `schedule` depois de 60 dias sem commits. O disparo principal (cron-job.org → `workflow_dispatch`) não é afetado. Só as reservas param, e voltam com qualquer commit.

## D-045 · Alerta de oferta do Nintendo Switch 2 (Etapa 10, 2026-12-16)
- **Pedido do dono:** ser avisado quando houver um desconto expressivo no Nintendo Switch 2.
- **Fonte dos preços:** não consultamos lojas. Os termos da Amazon e da KaBuM proíbem coleta automática, e serviços de histórico de preço não têm API gratuita e oficial. O alerta usa as ofertas que os sites que já coletamos publicam (Tecnoblog Achados, Adrenaline, Olhar Digital).
- **Alternativas:** preço abaixo de um teto escolhido pelo dono; só títulos com "menor preço" ou desconto grande; qualquer oferta brasileira do console.
- **Escolha do dono:** **qualquer oferta brasileira do console.** Muitos títulos não trazem preço ("uma das melhores ofertas até hoje"), então o dono julga pelo link.
- **Regra:** o item precisa ser oferta válida no Brasil (D-042), o título precisa citar "Switch 2" e não pode falar de jogos ou acessórios (jogo, game, controle, Joy-Con, Pro Controller, cartão, capa, case, película, acessório, amiibo). Esses continuam em Ofertas.
- **Na edição:** nova seção "🔔 Alerta: Nintendo Switch 2 em oferta", logo depois do cabeçalho, só com título e link. Ela fica fora do limite de 3 por seção e não ocupa vaga de Ofertas. A deduplicação impede que a mesma oferta volte no dia seguinte.
- **Limite:** o aviso chega com a edição das 05:50, não na hora em que a oferta sai. Uma oferta publicada só em site que não coletamos passa despercebida.

## D-046 · Resumo da semana aos domingos (Etapa 10, 2026-12-16)
- **Pedido do dono:** aos domingos, um levantamento do que de mais importante ocorreu na semana; na Economia, só como estava no começo e como terminou.
- **Escolhas do dono:**
  - **Formato:** a edição de domingo sai normal e ganha, no fim, o bloco "A semana (seg a sáb)".
  - **Cidades fora:** montar a semana exige guardar título e link de cada dia na branch `estado`, que é pública (revisão da D-021).
  - **Destaques escolhidos pelo Gemini:** uma chamada extra no domingo recebe só id, seção e título da semana e devolve só ids, do mais para o menos importante. Alternativa descartada: regra fixa (mais fontes sobre o mesmo fato, depois o mais recente).
- **Fidelidade:** o modelo não escreve texto. A validação local descarta id inventado ou repetido e limita a 3 por seção; o título e o link mostrados vêm sempre do registro guardado. Erro ou falta de cota: o bloco mostra "Destaques da semana indisponíveis hoje" (não há palpite) e mantém a Economia. Erro temporário ganha 1 nova tentativa em 30 s (D-041).
- **Economia:** sem requisição a mais. O coletor do BCB já pede 90 dias da série e agora guarda também o primeiro valor desde segunda-feira (`inicio_semana`). O bloco mostra, por exemplo, "Dólar comercial (venda): R$ 5,61 (30/11) → R$ 5,69 (04/12)"; vale também para a Selic. O IPCA é mensal e não entra.
- **Prompt:** `prompts/semana_v1.md`. No teste com 124 títulos reais de um dia (16/12), a primeira versão ("até 3 por seção") devolveu só 6 destaques; com "exatamente 3 por seção (ou todos, se houver menos)", devolveu 18, 3 por seção, ~6,7 mil tokens de entrada. Registro em `docs/avaliacao.md`.
- **Limite:** o primeiro domingo depois do merge só tem os dias desde o deploy; a semana fica completa a partir do segundo domingo. O comando `edicao --domingo` mostra o bloco numa prévia local.
- **Revisão (21/12): mensagem própria e parágrafos por área.** O primeiro bloco real (20/12) colava título e link no fim da edição. O dono pediu a semana numa mensagem nova e um resumo em parágrafos por assunto, no estilo dos resumos do radar.fin.
  - **Correção da D-010:** a versão de 16/12 mandava ao Gemini também os títulos das fontes do modo título. Agora o estado guarda `modo`, `texto` e `resumido`, e só registros do modo resumo vão ao LLM (teste de regressão). Registros antigos, sem esses campos, viram "só título".
  - **Escolhas do dono:** um parágrafo por área fixa (Brasil, Estado de SP, Economia e mundo, IA); Computadores e Tecnologia, que só têm fontes do modo título, entram em "Também na semana" com até 3 títulos por regra fixa (mais recentes, rodízio entre fontes), sem LLM.
  - **Primeira tentativa, descartada:** o Gemini escrevia o parágrafo livre, checado por `checar_resumo`. No teste com textos reais de 21/12, o subagente revisor achou 2 afirmações sem apoio no parágrafo de Brasil ("defendeu a soberania", palavra que não está na fonte; o anúncio dos shows da posse atribuído a Lula, quando foi da coordenação) e 4 exageros (ex.: "levou" no lugar de "vai levar"). As checagens automáticas não pegam esse tipo de erro.
  - **Escolha do dono depois da revisão:** **o parágrafo é montado com os resumos diários que já passaram pela fidelidade** (ou com o título, se o item saiu sem resumo). O Gemini só escolhe e ordena até 3 itens por área e devolve ids; nenhum texto novo do modelo. Menos fluido, tão confiável quanto a edição diária. Alternativas descartadas: texto livre + um segundo Gemini como juiz (o juiz também erra); texto livre como estava.
  - **Falha:** id inventado ou de outra área é descartado; erro ou falta de cota faz a área cair para até 3 títulos + link, sem palpite.
  - **Mensagem própria:** `Bloco.nova_mensagem` fecha a mensagem atual antes da semana (WhatsApp e Telegram); no e-mail, que é uma mensagem só, entra um divisor. Parágrafo longo é quebrado entre frases para caber nas mensagens de 640.
  - **Checagem de nomes (vale também para a edição diária):** nome com hífen ("GPT-Ada") dava falso positivo porque a normalização o separa em duas palavras; agora basta cada parte estar na fonte. Nome traduzido continua reprovado.
  - Prompt `semana_v2` (o `semana_v1` saiu). Testes manuais em `docs/avaliacao.md`.

## D-047 · Seções Justiça, Mundo, Negócios e Cultura; Ibovespa por notícia (Etapa 10, 2026-12-21)
- **Pedido do dono:** comparar o Jornal com o perfil radar.fin (posts de resumo diário e semanal) e levantar os assuntos que faltam. Dos 8 levantados (Justiça/PF, Mundo, Negócios, outros esportes, Cultura, Consumo, Ibovespa, Personalidades), o dono escolheu **Justiça/PF, Mundo, Negócios, Cultura e Ibovespa**.
- **Fontes:** testadas com o verificador do projeto e com leitura dos termos (tabela em `docs/fontes.md`). Agência Brasil (justiça, internacional, cultura) entra em modo **resumo** (CC BY 4.0); Conjur, BBC News Brasil, Startups.com.br e Olhar Digital (cinema e streaming) entram em modo **título** (D-010). Descartadas: ONU News (robots.txt), NeoFeed (termos proíbem coleta automatizada), PF e STF (sem feed acessível), Omelete e Exame (404), InfoMoney business (vazio). PF e STF aparecem pela Agência Brasil: justiça.
- **Agência Brasil: internacional** sai de Economia e vai para **Mundo**.
- **Ordem das seções:** Alerta, IA, Computadores, Tecnologia, Negócios, Brasil, Justiça, Mundo, Estado de SP, Cidades, Economia, Cultura, Ofertas, Futebol.
- **Ibovespa:** a regra é "números de economia só da API do BCB" e a série do Ibovespa no SGS (7) parou em 2019; as outras fontes do número não têm API oficial gratuita ou proíbem coleta. **Escolha do dono: só por notícia.** Na Economia, a notícia de bolsa mais recente ("Ibovespa" ou "bolsa", sem "Bolsa Família" nem "bolsa de estudos") ocupa a primeira das 3 vagas.
- **A semana:** Justiça, Mundo e Cultura ganham parágrafo (têm fonte do modo resumo); a área "Economia e mundo" vira "Economia". Negócios, que só tem fonte do modo título, entra em "Também na semana".
- **Tamanho:** até 12 itens a mais por edição.

## D-048 · Subtítulo curto da fonte no lugar do resumo do LLM (Etapa 10, 2026-12-22)
- **O que aconteceu:** na edição de 22/12, 5 dos 11 resumos do Gemini só repetiam o título e foram omitidos. O trecho das fontes trazia fatos novos, mas o prompt `resumo_v1` não pede nada além do título.
- **Tentativa descartada, prompt `resumo_v2`** (pedir um fato que não esteja no título): zerou a repetição, mas o revisor de fidelidade achou 2 afirmações sem apoio em 9. O critério era nenhuma. O modelo juntava numa frase fatos separados da fonte. Detalhes em `docs/avaliacao.md`.
- **Escolha do dono:** continuar no `resumo_v1` e, quando o trecho está em português e tem até 150 caracteres, usá-lo **como está**, sem LLM e sem a marca "(sem resumo)". É o subtítulo que a redação escreveu (Agência Câmara e Agência SP, sobretudo).
- **Não vai direto:** trecho em inglês (precisa de tradução), cortado pela fonte (termina em reticências) ou de fonte do modo título (D-010).
- **A semana:** esses itens entram pelo título, porque um subtítulo como "Objetivo é combater a prática…" não se entende sozinho.
- **Efeito na amostra:** repetidos de 5 para 1 em 10 notícias, com 4 itens a menos no Gemini.
- **Limite:** o trecho longo continua no `resumo_v1`, que às vezes só reescreve o título.
- **Correção junto:** o modelo às vezes devolve a palavra "null" como texto, que passava nas checagens e sairia na edição. Agora conta como sem resumo.
- **Avaliação:** `scripts/avaliar_fidelidade.py` conta os repetidos e grava num arquivo indicado (`--relatorio`); antes sobrescrevia o histórico de `docs/avaliacao.md`.

## D-049 · Seção "Modelos de IA" (Etapa 10, 2026-12-23)
- **Pedido do dono:** o lançamento do Claude Opus 5.6 e do Sonnet 5.6 (21/12) não saiu no jornal. Ele quer lançamentos de modelos de várias empresas e mudanças nos que já existem.
- **Por que faltou:** nenhuma fonte de IA era da Anthropic, e a matéria do Tecnoblog não coube nas 3 vagas de Tecnologia.
- **Fontes:** RSS oficiais do changelog do Claude, das notas de versão da OpenAI, do Google DeepMind e da Mistral (`docs/fontes.md`). Notícia de modelo já coletada em IA, Computadores, Tecnologia e Negócios também vai para a seção; é por aí que entram DeepSeek, Meta, xAI e Qwen.
- **Regra (`modelos_ia.py`), só pelo título e sem LLM:** lançamento ou mudança (preço, comportamento, desligamento). Novidade de aplicativo e caso de uso ("How Mozilla used GPT-6…") ficam fora. Calibrada com cerca de 350 títulos reais de dezembro; os casos viraram testes.
- **Vagas:** até 5, no máximo 2 por empresa, lançamentos primeiro. O mesmo lançamento em duas fontes ocupa uma vaga e não volta nos dias seguintes (consulta os títulos guardados no estado por 14 dias).
- **Só título e link** (D-010), mesmo quando a notícia vem de uma fonte do modo resumo. Em "A semana", entra em "Também na semana".
- **Coleta:** Tecnoblog, Tom's Hardware e Adrenaline passam de 10 para 50 itens lidos do mesmo feed, sem requisição a mais. Com 10, a matéria sobre o Claude nem era coletada.
- **Termos da Anthropic, decisão do dono:** os termos para consumidores proíbem acesso automatizado, salvo quando permitido. O feed é usado porque a própria página do changelog o oferece para leitura automática. É interpretação, não permissão expressa.
- **Descartados:** catálogo do OpenRouter (os termos proíbem coleta por scripts) e releases do GitHub (`robots.txt`).
- **Limite:** nome de modelo novo de uma empresa fora da lista só é reconhecido depois de incluído em `modelos_ia.py`.

## D-050 · A editoria do link decide a seção (Etapa 10, 2026-12-28)
- **O que aconteceu:** "Trump anuncia ataque militar contra Cuba" saiu em Economia. O feed do InfoMoney mistura editorias (3 das 10 notícias daquele dia não eram de economia) e era tratado todo como Economia. No mesmo dia, uma notícia de `/cultura/` veio no feed de Justiça da Agência Brasil.
- **Escolha do dono:** a primeira parte do caminho do link define a seção (`editorias.py`), só no InfoMoney e na Agência Brasil, que foram conferidos. Editoria desconhecida fica na seção do feed.
- **InfoMoney `/brasil/`** (clima e cotidiano) sai: a seção Brasil é governo federal e Congresso.
- **O modo não muda** (D-010): título do InfoMoney continua sem ir ao LLM, em qualquer seção.
- **Trade-off:** com o rodízio entre fontes, o InfoMoney pode ocupar uma das 3 vagas de Mundo e de Brasil.
- **Alternativa descartada:** só remover o que não é de economia. A notícia de Cuba teria sumido.
- **Limite:** o feed do InfoMoney só entrega 10 notícias por vez; quando várias são de outras editorias, sobram menos para Economia.
