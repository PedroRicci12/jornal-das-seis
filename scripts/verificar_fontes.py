"""Verifica fontes candidatas: robots.txt, uma requisição, itens e data.

Uso:
  uv run python scripts/verificar_fontes.py fontes/candidatas.toml
  uv run python scripts/verificar_fontes.py fontes/candidatas-cidades.local.toml \
      --saida docs/fontes-cidades.local.md

Sem --saida, imprime a tabela Markdown no terminal.
"""

import argparse
import sys
from pathlib import Path

import httpx

from jornal_das_seis.verificacao_fontes import carregar_candidatas, gerar_tabela, verificar_todas


def main() -> int:
    parser = argparse.ArgumentParser(description="Verifica fontes candidatas.")
    parser.add_argument("arquivo", type=Path, help="TOML com [[fonte]]")
    parser.add_argument("--saida", type=Path, help="grava a tabela neste arquivo")
    args = parser.parse_args()

    candidatas = carregar_candidatas(args.arquivo)
    with httpx.Client() as cliente:
        resultados = verificar_todas(candidatas, cliente)
    tabela = gerar_tabela(resultados)

    if args.saida:
        args.saida.write_text(tabela, encoding="utf-8")
        print(f"{len(resultados)} fontes verificadas; tabela em {args.saida}")
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        print(tabela)
    falhas = sum(1 for r in resultados if r.erro or r.status not in (200, None))
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
