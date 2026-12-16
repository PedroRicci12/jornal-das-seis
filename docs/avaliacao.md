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
