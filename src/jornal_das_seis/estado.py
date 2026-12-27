"""Estado: o que já foi enviado (D-021).

Para a deduplicação, guarda SÓ hashes e datas. D-046 (resumo da semana): guarda
também título e link das seções públicas de notícia, por 14 dias. NUNCA da seção
Cidades: um título municipal revelaria onde o dono mora (D-009), e a branch
`estado` é pública. Localmente, o arquivo fica em .estado/enviados.json (fora do Git).
"""

import json
from datetime import date, timedelta
from pathlib import Path

from pydantic import BaseModel, ValidationError

from jornal_das_seis.deduplicacao import hash_titulo
from jornal_das_seis.modelos import Item, Modo, Resumo, Secao

RETENCAO = timedelta(days=30)
RETENCAO_SEMANA = timedelta(days=14)
ARQUIVO_LOCAL = Path(".estado/enviados.json")
# D-046: só estas seções entram no resumo da semana (Cidades, Ofertas, Alerta e
# Futebol ficam de fora; Cidades por privacidade).
SECOES_DA_SEMANA = (
    Secao.IA,
    Secao.MODELOS_IA,
    Secao.COMPUTADORES,
    Secao.TECNOLOGIA,
    Secao.NEGOCIOS,
    Secao.BRASIL,
    Secao.JUSTICA,
    Secao.MUNDO,
    Secao.SAO_PAULO,
    Secao.ECONOMIA,
    Secao.CULTURA,
)


class RegistroSemana(BaseModel):
    """Notícia pública entregue num dia, para o resumo de domingo (D-046)."""

    id: str
    data: date
    secao: Secao
    titulo: str
    link: str
    fonte: str
    # Revisão de 21/12: só itens do modo "resumo" guardam texto (o resumo aprovado
    # ou o trecho) e só eles podem ir ao LLM (D-010). Registro antigo, sem estes
    # campos, vira "só título".
    modo: Modo = "titulo"
    texto: str = ""
    # O texto é um resumo diário que passou pela fidelidade (não o trecho da fonte).
    resumido: bool = False


class ErroEstado(Exception):
    pass


class Estado(BaseModel):
    links: dict[str, date] = {}  # id do item (hash do link canônico) -> data do envio
    titulos: dict[str, date] = {}  # hash do título normalizado -> data do envio
    # D-037: data (Brasília) da última edição entregue. A execução de reserva
    # do workflow usa isto para não mandar a mesma edição duas vezes.
    ultima_edicao: date | None = None
    semana: list[RegistroSemana] = []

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

    def registrar_semana(
        self, itens: list[Item], hoje: date, resumos: dict[str, Resumo] | None = None
    ) -> None:
        resumos = resumos or {}
        ja = {r.id for r in self.semana}
        for item in itens:
            if item.secao in SECOES_DA_SEMANA and item.id not in ja:
                texto, resumido = "", False
                if item.modo == "resumo":
                    resumo = resumos.get(item.id)
                    resumido = bool(resumo and resumo.com_resumo)
                    texto = resumo.texto if resumo and resumido else item.trecho
                self.semana.append(
                    RegistroSemana(
                        id=item.id,
                        data=hoje,
                        secao=item.secao,
                        titulo=item.titulo,
                        link=str(item.link),
                        fonte=item.fonte,
                        modo=item.modo,
                        texto=texto,
                        resumido=resumido,
                    )
                )
                ja.add(item.id)

    def da_semana(self, hoje: date) -> list[RegistroSemana]:
        """De segunda a sábado: os 6 dias antes de hoje (domingo)."""
        return [r for r in self.semana if hoje - timedelta(days=6) <= r.data < hoje]

    def podar(self, hoje: date) -> None:
        limite = hoje - RETENCAO
        self.links = {k: d for k, d in self.links.items() if d >= limite}
        self.titulos = {k: d for k, d in self.titulos.items() if d >= limite}
        self.semana = [r for r in self.semana if r.data >= hoje - RETENCAO_SEMANA]

    def salvar(self, caminho: Path) -> None:
        caminho.parent.mkdir(parents=True, exist_ok=True)
        dados = json.loads(self.model_dump_json())
        caminho.write_text(
            json.dumps(dados, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n"
        )
