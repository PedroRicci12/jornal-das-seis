"""Estado: o que já foi enviado (D-021).

Guarda SÓ hashes e datas, nunca título nem link: um título municipal
revelaria a cidade (D-009). No Actions, o arquivo vive na branch `estado`
(Etapa 8); localmente, em .estado/enviados.json (fora do Git).
"""

import json
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel, ValidationError

from jornal_das_seis.deduplicacao import hash_titulo
from jornal_das_seis.modelos import Item

RETENCAO = timedelta(days=30)
ARQUIVO_LOCAL = Path(".estado/enviados.json")


class ErroEstado(Exception):
    pass


class Estado(BaseModel):
    links: dict[str, date] = {}  # id do item (hash do link canônico) -> data do envio
    titulos: dict[str, date] = {}  # hash do título normalizado -> data do envio
    # D-037: data (Brasília) da última edição entregue. A execução de reserva
    # do workflow (05:45) usa isto para não mandar a mesma edição duas vezes.
    ultima_edicao: date | None = None

    @classmethod
    def carregar(cls, caminho: Path) -> Estado:
        if not caminho.exists():
            return cls()  # primeira execução
        try:
            return cls.model_validate_json(caminho.read_text(encoding="utf-8"))
        except (ValidationError, ValueError) as erro:
            raise ErroEstado(
                f"estado corrompido em {caminho.name}: {type(erro).__name__}"
            ) from None

    def ja_saiu_hoje(self, hoje: date) -> bool:
        return self.ultima_edicao == hoje

    def ja_enviado(self, item: Item) -> bool:
        return item.id in self.links or hash_titulo(item.titulo) in self.titulos

    def registrar(self, itens: list[Item], hoje: date) -> None:
        for item in itens:
            self.links[item.id] = hoje
            self.titulos[hash_titulo(item.titulo)] = hoje

    def podar(self, hoje: date) -> None:
        limite = hoje - RETENCAO
        self.links = {k: d for k, d in self.links.items() if d >= limite}
        self.titulos = {k: d for k, d in self.titulos.items() if d >= limite}

    def salvar(self, caminho: Path) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        dados = json.loads(self.model_dump_json())
        caminho.write_text(
            json.dumps(dados, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
