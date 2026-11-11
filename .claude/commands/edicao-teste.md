---
description: Gera a edição de hoje localmente (coleta real), sem enviar e sem gravar estado
---

Gere a edição do Jornal das Seis localmente e relate o resultado.

1. Rode **uma única vez**, salvando a saída num arquivo do scratchpad (coleta responsável: uma requisição por fonte):
   `uv run python -m jornal_das_seis edicao > <scratchpad>/edicao.txt 2>&1`
   e leia o arquivo. Não rode de novo só para ver outra parte.
2. Relate em português:
   - número de itens e de mensagens; a maior mensagem e se alguma passou do limite;
   - seções que ficaram vazias;
   - fontes indisponíveis (rodapé);
   - quantos itens saíram "(sem resumo)";
   - qualquer coisa estranha: item repetido, link faltando, placar sem sentido, data futura.
3. Mostre a edição só se eu pedir.

Proibido neste comando:
- enviar qualquer mensagem (não use `enviar-teste` nem nenhum canal);
- gravar ou alterar o estado (`.estado/`), commitar ou fazer push;
- ler o `.env`.

$ARGUMENTS
