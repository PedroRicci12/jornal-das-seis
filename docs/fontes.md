# Levantamento de fontes (Etapa 1)

Levantamento feito em **10/11/2026**. Cada URL foi testada pelo verificador, com uma requisição por fonte e o User-Agent do projeto:

```bash
uv run python scripts/verificar_fontes.py fontes/candidatas.toml
```

Para cada fonte foram conferidos o `robots.txt` (RFC 9309) e os **termos de uso**. A seção Cidades tem um relatório separado, fora do Git (D-009).

## Critério
Uma fonte entra se cumprir as quatro condições:
1. tem RSS ou API funcionando (HTTP 200, itens recentes);
2. o `robots.txt` permite;
3. os termos **não proíbem** coleta automatizada **nem uso por IA**, porque o resumo passa por um LLM;
4. é gratuita, sem cartão.

Para cada uma, o jornal publica só título, link e trecho ou resumo, sempre com o link para a fonte.

Os termos foram lidos nas páginas oficiais. A coluna "Termos" resume o que foi encontrado. **"Não localizados"** quer dizer que não achei uma página de termos com regras de conteúdo, o que é diferente de "permitido". Esses casos dependem da decisão sobre a política de uso.

## Resultado por seção

### IA
| Fonte | Tipo | robots.txt | Termos | Veredito |
|---|---|---|---|---|
| Google AI Blog | RSS | permitido | Termos gerais do Google; nada contra a leitura do blog | ✅ candidata |
| OpenAI News | RSS | permitido | Termos de serviço tratam do uso dos produtos; o RSS é oferecido no rodapé | ✅ candidata (o feed tem 1.375 itens: filtrar por data) |
| Hugging Face Blog | RSS | permitido | Termos tratam do Hub; nada contra o blog | ✅ candidata (901 itens: filtrar por data) |
| The Verge (IA) | RSS | permitido | Vox Media proíbe "robot, spider, scraper" para extrair ou copiar dados | ❌ termos |
| MIT Technology Review (IA) | RSS | permitido | Proíbe scrapers; termos de 2023 citam uso por empresas de IA | ❌ termos |

### Tecnologia
| Fonte | Tipo | robots.txt | Termos | Veredito |
|---|---|---|---|---|
| Tecnoblog | RSS | permitido | Página de termos recusa acesso automatizado (403); não localizados | ⚠️ depende da política |
| Olhar Digital | RSS | permitido | Só há política de privacidade; regras de conteúdo não localizadas | ⚠️ depende da política |
| Hacker News | API oficial | permitido | API pública e documentada | ✅ candidata (em inglês) |
| Canaltech | RSS | **bloqueado** (`Disallow: /rss/`) | – | ❌ robots.txt |
| Tecmundo | RSS | permitido | Hoje do Estadão, cujos termos vetam uso automatizado e treinamento de IA | ❌ termos |
| Ars Technica | RSS | permitido | Condé Nast proíbe bots e uso em LLMs, inclusive RAG, sem consentimento | ❌ termos |

### Computadores
| Fonte | Tipo | robots.txt | Termos | Veredito |
|---|---|---|---|---|
| Adrenaline | RSS | permitido | Página de termos não encontrada (404) | ⚠️ depende da política |
| Tom's Hardware | RSS | permitido | Future plc: página carregada por JavaScript, termos não lidos | ⚠️ depende da política |
| Hardware.com.br | RSS | permitido | **Proíbe spiders e mineração de dados** | ❌ termos (o robots.txt sozinho teria deixado passar) |

### Brasil (governo federal e Congresso)
| Fonte | Tipo | robots.txt | Termos | Veredito |
|---|---|---|---|---|
| Agência Brasil (política, últimas) | RSS | permitido | EBC: "Reprodução autorizada mediante indicação da fonte." | ✅ recomendada |
| Agência Câmara (últimas) | RSS | permitido | Reprodução gratuita citando "Câmara dos Deputados" | ✅ recomendada |
| Agência Senado | RSS | permitido | "A reprodução de matérias e fotografias é livre", com crédito | ✅ recomendada |
| Senado: Dados Abertos | API (XML) | 403 = sem restrição (RFC 9309) | Dados abertos oficiais | ✅ candidata (votações em plenário) |
| Câmara: Dados Abertos | API | permitido | Dados abertos oficiais | ⚠️ **HTTP 503 nas 3 tentativas de 10/11**; retestar na Etapa 3 |
| Planalto: notícias | RSS | permitido | – | ⚠️ feed parado (último item de 27/09/2026) |

Fica para a Etapa 3: o Diário Oficial da União (dados abertos da Imprensa Nacional e INLABS, que exige cadastro gratuito).

### Estado de São Paulo
| Fonte | Tipo | robots.txt | Termos | Veredito |
|---|---|---|---|---|
| Agência SP | RSS | permitido | "É permitida a reprodução para fins informativos ou educacionais" com condições | ✅ recomendada |
| Alesp: notícias | RSS | – | Nenhum RSS encontrado (o endereço testado deu 404) | ❌ sem feed |
| Alesp: Dados Abertos | XML | permitido | Portal oficial; licença não declarada | ⚠️ arquivos completos diários de 29 a 81 MB; normas sem atualização desde 2023; decidir na Etapa 3 |

### Cidades
Resumo sem nomes. O relatório completo está em `docs/fontes-cidades.local.md`, fora do Git.
- **3 de 5** prefeituras têm RSS funcionando, com `robots.txt` permitindo e itens de hoje.
- **2 de 5** não têm feed localizado. Uma devolve HTML em vez de RSS; a outra deu 404, e a página inicial não anuncia feed.
- **Querido Diário** (diários oficiais, CC-BY 4.0): a API falhou no TLS em 10/11, de duas redes diferentes. Pelo código-fonte público do projeto, **2 das 5** cidades têm coletor próprio. A cobertura das outras 3 precisa ser confirmada pela API quando ela voltar.

### Economia
| Fonte | Tipo | robots.txt | Termos | Veredito |
|---|---|---|---|---|
| BCB SGS (Selic 432, IPCA 433, dólar 1) | API | permitido | Dados abertos do BCB, licença **ODbL** | ✅ recomendada (única fonte de números) |
| BCB Olinda (Focus, PTAX) | API | **indisponível** (`robots.txt` com HTTP 502) | ODbL | ❌ pela RFC 9309, por enquanto; o dólar vem da SGS |
| Agência Brasil (economia, internacional) | RSS | permitido | Reprodução com indicação da fonte | ✅ recomendada |
| InfoMoney | RSS | permitido | Página lida é política de privacidade; regras de conteúdo não localizadas | ⚠️ depende da política |
| BBC News (business) | RSS | permitido | Página de termos dos feeds não encontrada (404) | ⚠️ depende da política (em inglês) |

### Futebol
| Fonte | Tipo | robots.txt | Termos | Veredito |
|---|---|---|---|---|
| football-data.org | API (token) | permitido | Plano gratuito "Free Forever", 10 chamadas/min | ✅ recomendada |

**Diferença em relação ao plano original:** a página de cobertura lista hoje **12 competições** gratuitas. Além das 7 combinadas, há Primeira Liga, Eredivisie, Championship, Copa do Mundo e Eurocopa. A página de preços não diz se o cadastro pede cartão nem o que acontece ao passar do limite, então isso será confirmado no cadastro e na documentação da API (Etapa 4).

## Fontes escolhidas (decisões D-010 a D-013)
Cada fonte tem um **modo**:
- **resumo**: o trecho da fonte pode ir para o LLM resumir;
- **título**: só título + link, porque os termos não foram localizados (D-010). O conteúdo não é enviado ao Gemini.

| Seção | Fonte | Idioma | Modo |
|---|---|---|---|
| IA | Google AI Blog | EN | resumo |
| IA | OpenAI News | EN | resumo |
| IA | Hugging Face Blog | EN | resumo |
| Tecnologia | Hacker News (API) | EN | título (a API só traz título e link) |
| Tecnologia | Tecnoblog | PT | título |
| Tecnologia | Olhar Digital | PT | título |
| Computadores | Adrenaline | PT | título |
| Computadores | Tom's Hardware | EN | título |
| Brasil | Agência Brasil: política | PT | resumo |
| Brasil | Agência Câmara | PT | resumo |
| Brasil | Agência Senado | PT | resumo |
| Brasil | Senado: votações (endpoint novo `/dadosabertos/votacao`) | PT | resumo |
| Estado de SP | Agência SP | PT | resumo |
| Cidades | 3 prefeituras com RSS (lista local, D-019; sem termos localizados) | PT | título |
| Economia | BCB SGS: Selic, IPCA e dólar | – | números da API, sem LLM |
| Economia | Agência Brasil: economia e internacional | PT | resumo |
| Economia | InfoMoney | PT | título |
| Economia | BBC News: business | EN | título |
| Futebol | football-data.org (10 competições, D-012) | – | dados da API, sem LLM |

**Pendências para as próximas etapas:**
- API da Câmara: retestar na Etapa 3.
- Alesp: só via Agência SP por enquanto (D-018).
- Diário Oficial da União e Diário Oficial do Estado: sem fonte estável (D-017).
- Cobertura do Querido Diário: quando a API voltar.
- Prefeituras sem feed: Etapa 3.
- Olinda (Focus): só se o `robots.txt` voltar a responder.
- Cadastro no football-data.org: Etapa 4.

## Seções novas: Justiça, Mundo, Negócios e Cultura (D-047, 21/12/2026)
Verificadas com `verificacao_fontes` (`robots.txt` pela RFC 9309 + 1 requisição) e leitura dos termos.

| Seção | Fonte | robots.txt | HTTP / itens | Termos | Modo |
|---|---|---|---|---|---|
| Justiça | [Agência Brasil: justiça](https://agenciabrasil.ebc.com.br/rss/justica/feed.xml) | permitido | 200 / 10 | CC BY 4.0, como as demais da Agência Brasil | resumo |
| Justiça | [Conjur](https://www.conjur.com.br/rss.xml) | permitido | 200 / 10 | página de termos sem regra de coleta | título |
| Mundo | [Agência Brasil: internacional](https://agenciabrasil.ebc.com.br/rss/internacional/feed.xml) | permitido | 200 / 10 | já usada (estava em Economia) | resumo |
| Mundo | [BBC News Brasil](https://feeds.bbci.co.uk/portuguese/rss.xml) | permitido | 200 / 31 | mesma situação do BBC business (termos dos feeds não encontrados) | título |
| Negócios | [Startups.com.br](https://startups.com.br/feed/) | permitido | 200 / 10 | página de termos sem regra de coleta | título |
| Cultura | [Agência Brasil: cultura](https://agenciabrasil.ebc.com.br/rss/cultura/feed.xml) | permitido | 200 / 10 | CC BY 4.0 | resumo |
| Cultura | [Olhar Digital: cinema e streaming](https://olhardigital.com.br/cinema-e-streaming/feed/) | permitido | 200 / 10 | mesma fonte já usada em Tecnologia | título |

**Descartadas:**
- **ONU News (pt):** o `robots.txt` bloqueia.
- **NeoFeed:** os termos proíbem "softwares de mineração ou coleta automatizada de dados".
- **Polícia Federal (gov.br):** RSS com 404.
- **STF:** RSS com HTTP 403.
- **Omelete e Exame (negócios):** feed com 404.
- **InfoMoney "business":** feed sem itens.

**Ibovespa:** a série do Ibovespa no SGS do BCB (código 7) parou em 30/09/2019. Sem outra fonte oficial e gratuita do número, o índice entra por notícia (D-047).


- **O robots.txt não basta.** O Hardware.com.br permite tudo no `robots.txt`, mas os termos proíbem spiders.
- **Termos sobre IA são novos e importam.** Quatro publicações (Vox Media, Condé Nast, MIT Technology Review e Estadão) proíbem scraping ou uso por IA. Como o nosso pipeline resume com um LLM, isso é decisivo.
- **Fontes públicas com licença clara** (Agência Brasil, Câmara, Senado, Agência SP, BCB) são a base mais segura.
- **Serviços públicos oscilam.** A Câmara, o Olinda e o Querido Diário falharam no dia do teste. Os coletores precisam isolar falhas, como já faz o verificador.

## Modelos de IA (D-049, 23/12/2026)
`robots.txt` conferido + 1 requisição por feed. Todas no modo **título**.

| Fonte | robots.txt | HTTP / itens | Termos |
|---|---|---|---|
| [Claude: changelog](https://claude.com/changelog/rss.xml) | permitido | 200 / 50 | os termos para consumidores vetam acesso automatizado, salvo quando permitido; o RSS é oferecido na página do changelog (decisão do dono, D-049) |
| [OpenAI: notas de versão](https://openai.com/products/release-notes/rss.xml) | permitido | 200 / 602 | mesma situação do OpenAI News |
| [Google DeepMind](https://deepmind.google/blog/rss.xml) | permitido | 200 / 100 | termos gerais do Google, como o Google AI Blog |
| [Mistral AI](https://mistral.ai/rss.xml) | permitido | 200 / 101 | sem termos específicos do blog |

**Descartadas:** OpenRouter (termos proíbem scripts), releases do GitHub (`robots.txt`), xAI (feed 404).
