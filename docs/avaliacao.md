# Avaliação de fidelidade do resumo

- **Data:** 2026-11-12
- **Modelo:** `gemini-3.5-flash-lite` · **prompt:** `resumo_v1` · **amostra:** `avaliacao\amostra_v1.json` (v1, montada em 2026-11-12, 10 notícias da Agência Brasil)
- **Aprovados nas checagens automáticas:** 10/10
- **Cota:** 1 requisição(ões), 1656 tokens de entrada, 491 de saída
- **Checagens:** números e nomes próprios do resumo precisam estar no título ou no trecho; tamanho ≤ 150. Não pegam paráfrase errada: para isso, a revisão humana abaixo e o subagente revisor.

| # | Notícia (fonte) | Resumo do modelo | Checagem | Motivos |
|---|---|---|---|---|
| 1 | [Precariedade do sistema prisional entra no debate da maioridade penal](https://agenciabrasil.ebc.com.br/politica/noticia/2026-11/precariedade-do-sistema-prisional-entra-no-debate-da-maioridade-penal) | Comissões da Câmara debateram a PEC 32/2015 sobre a redução da maioridade penal. | aprovado | — |
| 2 | [Projetos de lei que envolvem saúde feminina avançam na Câmara](https://agenciabrasil.ebc.com.br/politica/noticia/2026-11/projetos-de-lei-que-envolvem-saude-feminina-avancam-na-camara) | Projetos de lei sobre saúde e dignidade da mulher avançaram na Câmara dos Deputados. | aprovado | — |
| 3 | [Projetos de servidores públicos disputam sete prêmios de R$ 12 mil](https://agenciabrasil.ebc.com.br/politica/noticia/2026-11/projetos-de-servidores-publicos-disputam-sete-premios-de-r-12-mil) | Projetos criados por servidores públicos disputam o Prêmio Espírito Público. | aprovado | — |
| 4 | [Congresso prorroga por 60 dias MP que proíbe bets no país](https://agenciabrasil.ebc.com.br/politica/noticia/2026-11/congresso-prorroga-por-60-dias-mp-que-proibe-bets-no-pais) | O Congresso prorrogou por 60 dias a MP que proíbe as bets no país. | aprovado | — |
| 5 | [CLDF aprova reeleição de membros da Mesa Diretora](https://agenciabrasil.ebc.com.br/politica/noticia/2026-11/cldf-aprova-reeleicao-de-membros-da-mesa-diretora) | A CLDF aprovou proposta que autoriza a reeleição de membros da Mesa Diretora. | aprovado | — |
| 6 | [BNDES recebe selo Diamante de transparência pública pela quarta vez](https://agenciabrasil.ebc.com.br/economia/noticia/2026-11/bndes-recebe-selo-diamante-de-transparencia-publica-pela-quarta-vez) | O BNDES recebeu o selo Diamante do Radar Nacional da Transparência Pública. | aprovado | — |
| 7 | [Petrobras amplia capacidade de 11 plataformas sem novos investimentos](https://agenciabrasil.ebc.com.br/economia/noticia/2026-11/petrobras-amplia-capacidade-de-11-plataformas-sem-novos-investimentos) | A Petrobras ampliou a capacidade de produção de 11 plataformas sem novos investimentos. | aprovado | — |
| 8 | [Dólar cai 0,42% e fecha a R$ 5,56 com foco em pacote fiscal](https://agenciabrasil.ebc.com.br/economia/noticia/2026-11/dolar-cai-042-e-fecha-r-556-com-foco-em-pacote-fiscal) | O dólar caiu 0,42% e fechou a R$ 5,56 com foco em pacote fiscal. | aprovado | — |
| 9 | [Pacote fiscal prevê 120 dias para Congresso discutir supersalários](https://agenciabrasil.ebc.com.br/economia/noticia/2026-11/pacote-fiscal-preve-120-dias-para-congresso-discutir-supersalarios) | O pacote fiscal prevê 120 dias para o Congresso discutir supersalários. | aprovado | — |
| 10 | [Projeto quer retirar R$ 10,5 bi em subsídios ao diesel da meta fiscal](https://agenciabrasil.ebc.com.br/economia/noticia/2026-11/projeto-quer-retirar-r-105-bi-em-subsidios-ao-diesel-da-meta-fiscal) | Governo propôs retirar até R$ 10,5 bilhões em subsídios ao diesel da meta fiscal. | aprovado | — |

Crédito das notícias: Agência Brasil (EBC), reprodução autorizada mediante indicação da fonte.

## Revisão pelo subagente revisor-fidelidade (2026-11-12)
Revisão feita só com o título e o trecho de cada item, sem conhecimento externo.
- **ok: 9 · exagero: 1 · sem apoio: 0.**
- **Exagero** (Pacote fiscal / supersalários): a fonte diz "prazo de **até** 120 dias", e o resumo diz "prevê 120 dias". O teto virou prazo fixo. O título da própria fonte usa a mesma forma, e o LLM só o repetiu.
- Item 10 ("Governo propôs retirar até R$ 10,5 bilhões"): **ok**. O trecho atribui a proposta ao governo federal, e o "até" foi mantido. A checagem automática não verifica a palavra que abre a frase, então coube ao revisor confirmar.

## Checagem de grafia "-ãncia" (2026-12-01)
- **Fato:** nas edições de 26/11 ("vice-presidãncia") e 01/12 ("inteligãncia", "audiãncia"), resumos do `gemini-3.5-flash-lite` trocaram "ê" por "ã" em palavras terminadas em "-ência".
- **Não é o nosso código:** nada no pipeline mexe em acentos, e o texto vai e volta em JSON (`ensure_ascii=False`). A hipótese é um defeito do modelo. Não dá para confirmar, porque a resposta bruta não é guardada.
- **Checagem nova em `fidelidade.py`:** palavra com "ãnci" (não existe em português) que não esteja na fonte reprova o resumo com "grafia inválida". O item sai com o trecho da fonte, marcado "(sem resumo)". O texto do modelo nunca é corrigido.
- O prompt e o modelo não mudaram, então a avaliação da amostra fixa não foi refeita.

## Entidades HTML nos resumos (2026-12-02)
- **Fato:** na edição de 02/12, resumos do Gemini vieram com entidades HTML ("cria&ccedil;&atilde;o", "Previs&atilde;o", "1&ordm;"). Quando a entidade caía num nome ("Eun&iacute;cio"), a checagem de nomes lia "Eun" e reprovava o resumo: três itens saíram "(sem resumo)".
- **Não eram as fontes:** `limpar_html` já decodifica o HTML codificado duas vezes dos feeds da Agência Brasil, do Senado e da Câmara (testes novos em `test_coletor_rss.py`).
- **Correção:** o resumo do modelo passa por `html.unescape` antes das checagens. Decodificar não muda palavras nem sentido; o dono escolheu decodificar em vez de reprovar.
- O prompt e o modelo não mudaram, então a avaliação da amostra fixa não foi refeita.

## Seletor da semana: prompt `semana_v1` (2026-12-16)
- **O que faz:** escolhe ids dos destaques da semana (D-046). Não escreve texto, então as checagens de fidelidade do resumo não se aplicam; a validação é estrutural (id existe, sem repetição, até 3 por seção).
- **Teste manual com títulos reais:** 124 títulos públicos coletados em 16/12, como se fossem a semana.
  - Versão "até 3 por seção": 6 destaques, várias seções sem nenhum.
  - Versão final "exatamente 3 por seção (ou todos)": 18 destaques, 3 por seção, ~6,7 mil tokens de entrada e ~400 de saída. As escolhas foram plausíveis (ex.: imposto sobre big techs, Orçamento de 2027, intervenção nas linhas 8 e 9 da CPTM).
  - Observação: o mesmo fato pode aparecer em duas seções (o imposto sobre big techs em Tecnologia e em Economia); o prompt só pede para evitar repetição dentro da seção.
- **A conferir:** a primeira seleção de um domingo real.

## Resumo da semana em parágrafos: prompt `semana_v2` (2026-12-21)
- **Tentativa 1, texto livre do Gemini** (um parágrafo por área, checado por `checar_resumo` contra os textos da área), com textos reais de 21/12:
  - as checagens automáticas aprovaram 4 de 4 parágrafos, depois de corrigir o falso positivo de nome com hífen ("GPT-Ada");
  - **revisão do subagente revisor-fidelidade: 20 ok, 4 exageros, 2 sem apoio.** Economia saiu perfeito. Brasil teve 2 afirmações sem apoio ("defendeu a soberania", palavra ausente da fonte; o anúncio dos shows da posse atribuído a Lula, quando foi da coordenação). Exageros: "levou" no lugar de "vai levar" (SP), um pronunciamento de um senador virou "o Congresso debateu", "debateu" no lugar de "aprovou" e "A OpenAI apresentou" deduzido do nome do produto;
  - conclusão: num texto de várias frases, o modelo troca quem fez, o tempo verbal e o alcance do fato, e as checagens de números e nomes não pegam isso.
- **Versão final (escolha do dono):** o Gemini só escolhe e ordena até 3 ids por área; o parágrafo junta os resumos diários já aprovados pela fidelidade (ou o título, se o item saiu sem resumo). Rodada real de 21/12 (15 itens do modo resumo): 3 de 3 parágrafos montados, ~1,2 mil tokens de entrada. Um item sem resumo aprovado entrou pelo título em inglês ("Introducing OpenAI Voyager."), o que é fiel, mas menos fluido.
- **Erros temporários:** o Gemini respondeu HTTP 503 em várias chamadas do dia; com 2 falhas seguidas, a área caiu para a lista de títulos, como previsto.

## Resumo além do título: prompt `resumo_v2`, reprovado (2026-12-22)
- **Amostra:** `avaliacao/amostra_v2.json`, 10 notícias da edição de 22/12 (Agência Brasil, Câmara, Senado e Agência SP), com o resumo que o `resumo_v1` deu a cada uma. A notícia da OpenAI ficou fora porque não há licença clara para republicar o trecho.
- **Critério, definido antes do teste:** no máximo 1 resumo repetindo o título e nenhuma afirmação sem apoio.

| Versão | Repetem o título | Sem resumo | Revisão de fidelidade |
|---|---|---|---|
| `resumo_v1` (edição real) | 5/10 | 0 | não refeita |
| `resumo_v2`, 1ª redação | 0/10 | 1 | não feita: frases como "O pedido ocorreu…" não se entendiam sem o título, e "A semana" não mostra o título |
| `resumo_v2`, 2ª redação (frase que se entende sozinha) | 0/10 | 1 ("null" como texto) | **7 ok, 2 sem apoio** |

- **Sem apoio:** "2 mil frascos […], contemplando também municípios" (os 2 mil eram só da capital) e "foi recebida […] nesta segunda-feira" (segunda foi o dia do anúncio, não do recebimento).
- **Conclusão:** pedir mais fatos numa frase faz o modelo juntar fatos separados, e as checagens de números e nomes não pegam isso. O prompt em uso continua o `resumo_v1`; a solução adotada foi a D-048.
