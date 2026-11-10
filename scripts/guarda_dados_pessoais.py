"""Bloqueia dados pessoais do .env antes que entrem no Git.

Uso:
  uv run python scripts/guarda_dados_pessoais.py --staged            # hook pre-commit
  uv run python scripts/guarda_dados_pessoais.py --mensagem ARQUIVO  # hook commit-msg
  uv run python scripts/guarda_dados_pessoais.py --historico         # todo o histórico

Nunca imprime valores: só o nome da variável e onde ela apareceu.
"""

import argparse
import sys
from pathlib import Path

from jornal_das_seis.config import Config
from jornal_das_seis.fontes import carregar_todas_fontes
from jornal_das_seis.privacidade import (
    alvos_da_config,
    alvos_das_fontes_privadas,
    executar_guarda,
)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    modo = parser.add_mutually_exclusive_group(required=True)
    modo.add_argument("--staged", action="store_true", help="confere o que está em stage")
    modo.add_argument("--mensagem", type=Path, metavar="ARQUIVO", help="confere a mensagem")
    modo.add_argument("--historico", action="store_true", help="varre todas as refs")
    args = parser.parse_args()

    # Valores do .env + cidades (fontes privadas, fora do Git, D-009)
    alvos = alvos_da_config(Config())
    alvos |= alvos_das_fontes_privadas(carregar_todas_fontes(Path("fontes/fontes.toml")))
    if args.staged:
        return executar_guarda("staged", alvos)
    if args.mensagem:
        return executar_guarda("mensagem", alvos, arquivo=args.mensagem)
    return executar_guarda("historico", alvos)


if __name__ == "__main__":
    sys.exit(main())
