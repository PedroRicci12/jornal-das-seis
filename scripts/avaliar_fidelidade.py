"""Teste de fidelidade do resumo numa amostra FIXA (avaliacao/amostra_v2.json).

Roda o Gemini uma vez sobre a amostra, aplica as checagens automáticas
(números, nomes próprios, tamanho), conta os resumos que só repetem o título e
grava o relatório no arquivo indicado. O histórico comentado fica em
docs/avaliacao.md, que este script não toca.
Não roda no CI (usa rede e cota). Rode quando mudar o prompt ou o modelo.

Uso: uv run python scripts/avaliar_fidelidade.py --relatorio ARQ [--com-fontes ARQ]
     [--amostra avaliacao/amostra_v2.json]
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

from jornal_das_seis.config import Config
from jornal_das_seis.log import configurar_logs
from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.montagem import repete_o_titulo
from jornal_das_seis.resumidores.gemini import VERSAO_PROMPT, ResumidorGemini

AMOSTRA = Path("avaliacao/amostra_v2.json")


def _celula(texto: str | None) -> str:
    return (texto or "—").replace("|", "/").replace("\n", " ")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--amostra", type=Path, default=AMOSTRA)
    parser.add_argument("--relatorio", type=Path, required=True)
    parser.add_argument("--com-fontes", type=Path, help="fonte x resumo, para o revisor")
    args = parser.parse_args()
    config = Config()
    configurar_logs(config.segredos())
    if not config.gemini_api_key:
        print("Falta GEMINI_API_KEY no .env.")
        return 1
    dados = json.loads(args.amostra.read_text(encoding="utf-8"))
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
    repetidos = sum(
        1
        for i in itens
        if (resumos[i.id].com_resumo or resumos[i.id].direto)
        and repete_o_titulo(resumos[i.id].texto, i.titulo)
    )
    linhas = [
        "# Avaliação de fidelidade do resumo",
        "",
        f"- **Data:** {datetime.now(UTC).date().isoformat()}",
        f"- **Modelo:** `{m.modelo}` · **prompt:** `{VERSAO_PROMPT}` · **amostra:** "
        f"`{args.amostra.as_posix()}` ({dados['versao']}, montada em {dados['montada_em']}, "
        f"{len(itens)} notícias)",
        f"- **Aprovados nas checagens automáticas:** {aprovados}/{len(itens)}",
        f"- **Só repetem o título (omitidos na edição):** {repetidos}/{len(itens)}",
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
        if resumos[item.id].direto:
            bruto, motivos, veredito = resumos[item.id].texto, [], "direto da fonte"
        linhas.append(
            f"| {n} | [{_celula(item.titulo)}]({item.link}) | {_celula(bruto)} | {veredito} "
            f"| {_celula('; '.join(motivos))} |"
        )
    if m.motivos:
        linhas += ["", f"Motivos gerais: {'; '.join(m.motivos)}"]
    linhas += [
        "",
        "Crédito das notícias: " + " ".join(sorted({d["credito"] for d in dados["itens"]})),
    ]
    args.relatorio.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    if args.com_fontes:
        # Arquivo para o subagente revisor-fidelidade (fica fora do repositório)
        blocos = ["# Amostra fixa: fonte x resumo"]
        for item in itens:
            if resumos[item.id].direto:
                continue  # texto da própria fonte: nada a revisar
            bruto, _ = resumidor.avaliacao.get(item.id, (None, []))
            blocos.append(
                f"## {item.id}\n- Título: {item.titulo}\n- Trecho da fonte: {item.trecho}\n"
                f"- Resumo do LLM: {bruto}"
            )
        args.com_fontes.write_text("\n\n".join(blocos) + "\n", encoding="utf-8")
        print(f"Fonte x resumo gravado em {args.com_fontes}")
    print(
        f"{aprovados}/{len(itens)} aprovados, {repetidos} só repetem o título; "
        f"relatório em {args.relatorio}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
