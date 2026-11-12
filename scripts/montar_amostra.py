"""Monta a amostra FIXA do teste de fidelidade (rode uma vez; depois a amostra não muda).

Fonte: Agência Brasil (EBC), cujos termos dizem "Reprodução autorizada mediante
indicação da fonte". Cada item guarda o link e o crédito.

Uso: uv run python scripts/montar_amostra.py [--saida avaliacao/amostra_v1.json]
"""

import argparse
import json
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from jornal_das_seis.coletores.rss import ColetorRSS
from jornal_das_seis.fontes import Fonte

FEEDS = {
    "Agência Brasil: política": "https://agenciabrasil.ebc.com.br/rss/politica/feed.xml",
    "Agência Brasil: economia": "https://agenciabrasil.ebc.com.br/rss/economia/feed.xml",
}
CREDITO = "Agência Brasil (EBC). Reprodução autorizada mediante indicação da fonte."


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--saida", type=Path, default=Path("avaliacao/amostra_v1.json"))
    parser.add_argument("--por-feed", type=int, default=5)
    args = parser.parse_args()
    if args.saida.exists():
        print(f"{args.saida} já existe: a amostra é fixa. Para outra, use outro nome (v2).")
        return 1

    agora = datetime.now(UTC)
    amostra = []
    with httpx.Client() as cliente:  # uma requisição por feed
        for nome, url in FEEDS.items():
            fonte = Fonte(
                secao="brasil",
                nome=nome,
                tipo="rss",
                url=url,
                modo="resumo",
                idioma="pt",
                max_itens=args.por_feed,
            )
            for item in ColetorRSS(fonte, janela=timedelta(days=7)).coletar(cliente, agora):
                amostra.append(
                    {
                        "id": item.id,
                        "fonte": item.fonte,
                        "titulo": item.titulo,
                        "trecho": item.trecho,
                        "link": str(item.link),
                        "publicado_em": item.publicado_em.isoformat()
                        if item.publicado_em
                        else None,
                        "credito": CREDITO,
                    }
                )
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(
        json.dumps(
            {"versao": "v1", "montada_em": agora.date().isoformat(), "itens": amostra},
            ensure_ascii=False,
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    print(f"{len(amostra)} itens gravados em {args.saida}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
