"""Teste de fidelidade do resumo numa amostra FIXA (avaliacao/amostra_v1.json).

Roda o Gemini uma vez sobre a amostra, aplica as checagens automáticas
(números, nomes próprios, tamanho) e grava o relatório em docs/avaliacao.md.
Não roda no CI (usa rede e cota). Rode quando mudar o prompt ou o modelo.

Uso: uv run python scripts/avaliar_fidelidade.py
"""

import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

from jornal_das_seis.config import Config
from jornal_das_seis.log import configurar_logs
from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.resumidores.gemini import VERSAO_PROMPT, ResumidorGemini

AMOSTRA = Path("avaliacao/amostra_v1.json")
RELATORIO = Path("docs/avaliacao.md")


def _celula(texto: str | None) -> str:
    return (texto or "—").replace("|", "/").replace("\n", " ")


def main() -> int:
    config = Config()
    configurar_logs(config.segredos())
    if not config.gemini_api_key:
        print("Falta GEMINI_API_KEY no .env.")
        return 1
    dados = json.loads(AMOSTRA.read_text(encoding="utf-8"))
    itens = [
        Item(
            id=d["id"],
            secao=Secao.BRASIL,
            fonte=d["fonte"],
            titulo=d["titulo"],
            link=d["link"],
            trecho=d["trecho"],
            modo="resumo",
            idioma="pt",
        )
        for d in dados["itens"]
    ]
    with httpx.Client() as cliente:
        resumidor = ResumidorGemini(config.gemini_api_key, cliente)
        resumos = {r.item_id: r for r in resumidor.resumir(itens)}

    m = resumidor.metricas
    aprovados = sum(1 for r in resumos.values() if r.com_resumo)
    linhas = [
        "# Avaliação de fidelidade do resumo",
        "",
        f"- **Data:** {datetime.now(UTC).date().isoformat()}",
        f"- **Modelo:** `{m.modelo}` · **prompt:** `{VERSAO_PROMPT}` · **amostra:** "
        f"`{AMOSTRA.as_posix()}` ({dados['versao']}, montada em {dados['montada_em']}, "
        f"{len(itens)} notícias da Agência Brasil)",
        f"- **Aprovados nas checagens automáticas:** {aprovados}/{len(itens)}",
        f"- **Cota:** {m.requisicoes} requisição(ões), {m.tokens_entrada} tokens de entrada, "
        f"{m.tokens_saida} de saída",
        "- **Checagens:** números e nomes próprios do resumo precisam estar no título ou no "
        "trecho; tamanho ≤ 150. Não pegam paráfrase errada: para isso, a revisão humana abaixo "
        "e o subagente revisor.",
        "",
        "| # | Notícia (fonte) | Resumo do modelo | Checagem | Motivos |",
        "|---|---|---|---|---|",
    ]
    for n, item in enumerate(itens, start=1):
        bruto, motivos = resumidor.avaliacao.get(item.id, (None, ["sem resposta"]))
        veredito = "aprovado" if resumos[item.id].com_resumo else "reprovado"
        linhas.append(
            f"| {n} | [{_celula(item.titulo)}]({item.link}) | {_celula(bruto)} | {veredito} "
            f"| {_celula('; '.join(motivos))} |"
        )
    if m.motivos:
        linhas += ["", f"Motivos gerais: {'; '.join(m.motivos)}"]
    linhas += [
        "",
        "Crédito das notícias: Agência Brasil (EBC), reprodução autorizada mediante "
        "indicação da fonte.",
    ]
    RELATORIO.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    if len(sys.argv) > 2 and sys.argv[1] == "--com-fontes":
        # Arquivo para o subagente revisor-fidelidade (fica fora do repositório)
        blocos = ["# Amostra fixa: fonte x resumo"]
        for item in itens:
            bruto, _ = resumidor.avaliacao.get(item.id, (None, []))
            blocos.append(
                f"## {item.id}\n- Título: {item.titulo}\n- Trecho da fonte: {item.trecho}\n"
                f"- Resumo do LLM: {bruto}"
            )
        Path(sys.argv[2]).write_text("\n\n".join(blocos) + "\n", encoding="utf-8")
        print(f"Fonte x resumo gravado em {sys.argv[2]}")
    print(f"{aprovados}/{len(itens)} aprovados; relatório em {RELATORIO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
