# Pesquisa: canal de transmissão e equipe (narrador/comentaristas) por jogo

Data da pesquisa: 2026-11-18. Somente leitura: nenhum código, nenhuma mudança de configuração.
Requisições de teste feitas à mão (uma por URL), com User-Agent que identifica o projeto.
Jogos usados de referência: 35ª rodada do Brasileirão (18/11/2026), por exemplo Cruzeiro x Palmeiras e Coritiba x Santos.

## Pergunta

Existe uma fonte **gratuita** (sem cartão) e que **permita coleta automatizada** para dizer, em cada jogo das 10 competições
que o jornal já mostra (`BSA, PL, PD, SA, BL1, FL1, CL, ELC, WC, EC`):

- (a) o canal brasileiro (TV aberta, paga, streaming, YouTube);
- (b) a equipe de transmissão (narrador e comentaristas)?

## Resposta curta

- **(b) Equipe de transmissão: não existe fonte estruturada.** Nenhuma API, feed ou agenda testada traz narrador ou
  comentaristas. Essa informação só aparece em matérias avulsas (Lance, sites de torcida como NetVasco/NetFlu,
  posts de emissoras em redes sociais), publicadas horas antes do jogo, sem formato fixo e em sites cujos termos
  proíbem reprodução. **Inviável.**
- **(a) Canal: os dados existem, mas nenhuma fonte é ao mesmo tempo gratuita, completa e permitida.**
  As fontes que têm o canal certo (ge, Futebol na TV, Live Soccer TV) proíbem coleta automatizada ou reprodução,
  ou não publicam termos. A única API que permite coleta (TheSportsDB) só entrega o dado útil no plano pago (US$ 9/mês).

## Tabela comparativa

| Fonte | Canal BR? | Narrador? | Antecedência observada | Custo / cartão | Termos e robots.txt | Formato | Veredito |
|---|---|---|---|---|---|---|---|
| **football-data.org** (já usado) | Não | Não | — | Grátis | Permitido (já em uso, D-012) | API JSON | Não tem o dado |
| **TheSportsDB** API v1, chave grátis `123` | Sim, mas truncado: `lookuptv` devolve no máx. 2 linhas e `eventstv` 1 linha no plano grátis; nos 3 jogos BR testados **nenhum canal brasileiro** apareceu (vieram Israel, Alemanha, Irlanda) | Não | Jogos do dia e futuros | Grátis limitado; dado completo só no Premium **US$ 9/mês** (pago) | Termos permitem usar os endpoints da API ("You can scrape... content returned from the API using the official end points"); proíbem raspar o site. robots.txt libera `/` | API JSON | **Descartada**: grátis não serve, completo é pago |
| **ge.globo** `/agenda/` | Sim, e bom: campo `liveWatchSources` por jogo (Premiere, sportv, Globo, globoplay, Disney+, HBO Max...) | Não | ~2 dias para trás e para frente | Grátis, sem conta | robots.txt não bloqueia `/agenda/`, **mas os Termos de Uso Globo** (link no rodapé do ge) proíbem "usar qualquer meio automatizado para acessar o Serviço" e "fazer uso de ferramentas de data mining, coleta de dados ou extração de dados" | HTML com JSON embutido (GraphQL interno, não documentado) | **Descartada** pelos termos |
| **Futebol na TV** (futebolnatv.com.br) | Sim, por jogo ("Transmissão: PREMIERE 2") | Não | Ontem, hoje, amanhã | Grátis (tem assinatura opcional) | robots.txt `Allow: /`, mas o rodapé e os termos dizem "É proibida a reprodução parcial ou total do nosso conteúdo" | HTML | **Descartada** pelos termos |
| **Live Soccer TV** (livesoccertv.com) | Sim, em JSON-LD `BroadcastEvent` por país (ex.: Coritiba x Santos → Premiere, TV Record, Globoplay, sportv play) | Não | Dias | Grátis | robots.txt só bloqueia 2 scripts; **página de termos não encontrada** (só política de privacidade). Sem permissão clara | HTML + JSON-LD | **Descartada** por falta de permissão explícita (regra do projeto: na dúvida, não usar) |
| **CBF** (cbf.com.br) | Não na tabela consultada | Não | — | Grátis | robots.txt inexistente (404); Termos vedam "cópia... reprodução, difusão... utilização, comercial ou não comercial, não especificamente autorizada" | HTML | **Descartada** (sem dado e termos restritivos) |
| **ESPN** API não oficial (`site.api.espn.com`) | Campos `broadcasts`/`geoBroadcasts` existem mas vieram **vazios** para os 6 jogos do Brasileirão de 18/11 | Não | — | Grátis | API não documentada nem oficial; uso não autorizado | API JSON | **Descartada** (sem dado e não oficial) |
| **Sofascore / Flashscore** | Têm canais por país | Não | — | Grátis | Sofascore devolveu 403 ao nosso User-Agent já no robots.txt; Flashscore bloqueia `/ao-vivo/`, `/proximos/` no robots.txt; termos da Livesport proíbem raspagem | API interna / HTML | **Descartadas** |
| **Sportmonks, SoccersAPI** | Têm endpoint de TV | Não | — | Pagos (plano grátis da Sportmonks não cobre Brasileirão) | — | API JSON | **Descartadas** pelo custo (não testadas) |
| **Matérias "onde assistir" / "quem narra"** (Lance, Goal, 90min, sites de torcida) | Sim, em texto livre | **Às vezes**, só jogos grandes e times específicos | Horas antes | Grátis | Conteúdo editorial; reprodução proibida na maioria. Só daria para usar como **notícia** (título + link) se vierem de um RSS já permitido | Texto livre | Não é fonte de dado estruturado |

## Requisições de exemplo testadas (18/11/2026)

TheSportsDB, canais de Coritiba x Santos (id 2398532), chave grátis:

```
GET https://www.thesportsdb.com/api/v1/json/123/lookuptv.php?id=2398532
→ {"tvevent":[{"strCountry":"Israel","strChannel":"Sport 4 IL", ...}]}
```

Cruzeiro x Palmeiras (2398533) → Alemanha "Sportdigital Fussball" e Irlanda "Premier Sports 2 IE"; Flamengo x Athletico (2398534) → vazio.
Filtro por país: `eventstv.php?d=2026-11-18&a=Brazil&s=Soccer` → 1 linha só (Juventus x OH Leuven feminino, "Fox Sports 1 BR").

ge.globo `https://ge.globo.com/agenda/` (HTML, campo `liveWatchSources`), testado só para avaliar o conteúdo:
Cruzeiro x Palmeiras → `Premiere`; Flamengo x Athletico-PR → `sportv, Premiere, globoplay`; São Paulo x Fluminense (19/11) → `Premiere, Globo, globoplay`.

Futebol na TV `https://www.futebolnatv.com.br/aovivo/cruzeiro-x-palmeiras-696cf33f161ea.html` → "Transmissão: PREMIERE 2".

Live Soccer TV `https://www.livesoccertv.com/pt/match/coritiba-vs-santos/1nc1d` → JSON-LD com Premiere, TV Record, Globoplay e sportv play (Brasil).

ESPN `https://site.api.espn.com/apis/site/v2/sports/soccer/bra.1/scoreboard?dates=20261118` → `broadcasts: []` nos 6 jogos.

## Observação sobre confiabilidade

As fontes discordam entre si: para Coritiba x Santos o ge mostra só Premiere, e o Live Soccer TV inclui TV Record.
Mesmo uma fonte permitida exigiria cuidado para não publicar canal errado (regra do projeto: não inventar).

## Complemento (18/11/2026): Cazé TV, ESPN Brasil e Globo

Pedido do dono: a seção Futebol deveria "sempre buscar a agenda da Cazé TV, da ESPN Brasil e também no site da Globo".

| Emissora | Agenda oficial | Coleta automatizada permitida? | Custo | O que daria | Veredito |
|---|---|---|---|---|---|
| **Cazé TV** | Não há site próprio com agenda: `cazetv.com`, `cazetv.com.br` e as variantes com `www` não resolveram (erro de DNS no teste). A agenda pública é a aba "Ao vivo" do canal no YouTube (`UCZiYbVptd3PVPf4f6eR6UaQ`, confirmado pelo `og:title` "CazéTV") | **Sim, pela YouTube Data API v3 oficial.** O RSS do canal (`/feeds/videos.xml`) está **bloqueado** no robots.txt do YouTube, assim como `/results` e `/youtubei/`, então só a API serve. As políticas de desenvolvedor proíbem raspar o YouTube | Chave de API grátis (Conta Google + projeto no Cloud console). A documentação não fala de faturamento nem de pagar por cota: cota extra se pede por formulário. Cota padrão: 10.000 unidades/dia; `search.list` gasta 1 unidade, mas em um balde próprio de **100 chamadas/dia**. Cota estourada devolve **HTTP 403 `quotaExceeded`** (recusa, não cobra). Reinicia à meia-noite do Pacífico | Título e horário previsto de cada live agendada (`search.list?part=snippet&channelId=UCZiYbVptd3PVPf4f6eR6UaQ&eventType=upcoming&type=video`, depois `videos.list?part=liveStreamingDetails` para `scheduledStartTime`, 1 unidade). **Não traz narrador.** O jogo teria de ser reconhecido no título livre (ex.: "TIME A X TIME B"), o que é frágil | **Viável com ressalvas**, só para dizer "tem na Cazé TV (YouTube)". Não testado: não há chave (ver abaixo) |
| **ESPN Brasil** | **Não há grade de programação oficial.** `espn.com.br/programacao` redireciona para `/watch/calendario/`, que dá 404; `/guia-de-tv` e `/onde-assistir` também dão 404. O menu "Programação" do site aponta para uma matéria, não para uma grade. Existe `https://www.espn.com.br/futebol/calendario` (200), com coluna "TV", mas o campo `broadcasts` veio **vazio** em todos os jogos da LaLiga e do Brasileirão testados | **Não.** Os Termos de Uso Disney (link no rodapé: `disneytermsofuse.com/brazilian-portuguese/`) proíbem usar "scraper" para "compilar, construir, criar ou contribuir com a coleta de dados", exceto spiders de buscadores. A API `site.api.espn.com` não é documentada e não tem termos próprios; vale o mesmo termo Disney. O robots.txt do espn.com.br não bloqueia `/futebol/calendario` | Grátis | Nada útil: canal vazio até no site da própria ESPN | **Descartada** (termos e dado vazio) |
| **Globo (ge)** | `https://ge.globo.com/agenda/`: 200, título "Agenda de Jogos de Hoje \| ge", URL canônica igual. É a página certa: lista os jogos do dia com o canal (Globo, sportv, Premiere e também Disney+, HBO Max etc.) | **Não, veredito confirmado.** Os Termos de Uso Globo (rodapé do ge, `login.globo.com/termosUso/6760`) proíbem "(x) usar qualquer meio automatizado para acessar o Serviço" e "(xiii) fazer uso de ferramentas de data mining, coleta de dados ou extração de dados" | Grátis | O melhor dado de canal, mas proibido coletar | **Só como link** |

### Cazé TV: o que falta para testar e as ressalvas

- **Teste real não feito**: exige uma chave de API que o dono precisaria criar (Google Cloud console → ativar
  "YouTube Data API v3" → Credenciais → Chave de API). Nenhum resultado foi inventado. Ao criar, conferir na tela
  se o console **não** pede conta de faturamento (a documentação da API não menciona faturamento, mas isso só se
  confirma na hora).
- A chave seria um segredo novo (`.env` + secret do GitHub). Ela vai na query string, então vale a mesma regra
  do CallMeBot: nunca registrar URL em log.
- `liveBroadcasts.list` **não serve**: exige OAuth e o filtro `mine` só lista as transmissões do próprio dono.
- **Políticas de desenvolvedor do YouTube** que se aplicam:
  - deixar claro que o YouTube é a fonte (III.F.2.a);
  - guardar dados por no máximo 30 dias (III.E.4.d), o que o projeto já cumpre, porque guarda só hashes;
  - não raspar (III.E.6);
  - ter uma **política de privacidade** que avise que o cliente usa os YouTube API Services (III.A.2). Para um
    projeto de um usuário só, bastaria uma seção curta no README, mas é uma exigência a cumprir.
- **Cobertura limitada**: a Cazé TV transmite um jogo por rodada do Brasileirão (o mesmo da Record, segundo o Lance)
  e algumas ligas europeias. Para os outros jogos, a resposta continua sendo "não sei". Uma busca por edição
  (1 de 100/dia) mais um `videos.list` caberia folgado na cota.

## Links "onde assistir" testados (18/11/2026)

| Emissora | URL | Status | Serve como link? |
|---|---|---|---|
| Globo | `https://ge.globo.com/agenda/` | 200 | **Sim**: mostra o canal de cada jogo, inclusive de outras emissoras |
| Cazé TV | `https://www.youtube.com/@CazeTV/streams` | 200 | Sim: lista as lives, inclusive as agendadas |
| ESPN Brasil | `https://www.espn.com.br/futebol/calendario` | 200 | Fraco: tem coluna "TV", mas veio vazia nos jogos testados |

## Recomendação

**Não há fonte viável para a equipe de transmissão nem para o canal de todos os jogos.** Em ordem de recomendação:

1. **Equipe de transmissão**: abandonar. Não existe em formato estruturado em lugar nenhum.
2. **(recomendada) Só links**: uma linha fixa "onde assistir" com o link da agenda do ge
   (`https://ge.globo.com/agenda/`), que já cobre também os canais da Cazé TV e da ESPN/Disney+, e opcionalmente
   o link das lives da Cazé TV (`https://www.youtube.com/@CazeTV/streams`). Custo zero, nenhuma coleta, nenhum
   risco de canal errado. A ESPN fica de fora como link, porque a página dela não mostra canal.
3. **(opcional, etapa futura) Cazé TV pela YouTube Data API**: única "busca automática" permitida das três. Daria
   "jogo X: ao vivo na Cazé TV (YouTube)" para os poucos jogos que ela transmite. Exige que o dono crie uma chave,
   confirme que não pede faturamento, aceite a política de privacidade obrigatória e aceite o reconhecimento frágil
   do jogo pelo título da live. Deve ter plano próprio e uma decisão D-0xx.
4. **ESPN e Globo como busca automática: não.** Os termos da Disney e da Globo proíbem. Pagar a TheSportsDB
   (US$ 9/mês) viola a regra de custo zero.

Fontes do complemento: [cota da YouTube Data API](https://developers.google.com/youtube/v3/determine_quota_cost),
[primeiros passos](https://developers.google.com/youtube/v3/getting-started), [erros (quotaExceeded)](https://developers.google.com/youtube/v3/docs/errors),
[search.list](https://developers.google.com/youtube/v3/docs/search/list), [liveBroadcasts.list](https://developers.google.com/youtube/v3/live/docs/liveBroadcasts/list),
[políticas de desenvolvedor do YouTube](https://developers.google.com/youtube/terms/developer-policies),
[Termos de Uso Disney](https://disneytermsofuse.com/brazilian-portuguese/), [robots.txt do YouTube](https://www.youtube.com/robots.txt).

Fontes consultadas: [documentação TheSportsDB](https://www.thesportsdb.com/documentation),
[termos TheSportsDB](https://www.thesportsdb.com/docs_terms_of_use.php), [preços TheSportsDB](https://www.thesportsdb.com/pricing),
[termos Globo](https://login.globo.com/termosUso/6760), [termos Futebol na TV](https://www.futebolnatv.com.br/info/termo-de-uso),
[termos CBF](https://www.cbf.com.br/termos-de-uso), [Lance: divisão dos direitos 2026](https://www.lance.com.br/lance-negocios/onde-assistir-ao-brasileirao-2026-entenda-divisao-dos-direitos-de-transmissao.html),
[Sportmonks TV stations](https://docs.sportmonks.com/v3/endpoints-and-entities/endpoints/tv-stations), [SoccersAPI broadcast](https://docs.soccersapi.com/broadcast/).
