"""Seção "Modelos de IA" (D-049), calibrada com títulos reais de dezembro de 2026."""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from jornal_das_seis.coletores.base import ResultadoColeta
from jornal_das_seis.edicao import gerar_edicao
from jornal_das_seis.estado import SECOES_DA_SEMANA, Estado
from jornal_das_seis.fontes import carregar_fontes
from jornal_das_seis.modelos import Item, Secao
from jornal_das_seis.modelos_ia import classificar, empresa, separar_modelos
from jornal_das_seis.resumidor import ResumidorSemResumo
from jornal_das_seis.selecao import selecionar
from jornal_das_seis.semana import SECOES_DA_LISTA

AGORA = datetime(2026, 12, 22, 8, 50, tzinfo=UTC)


def _item(n, titulo, secao=Secao.MODELOS_IA, fonte="Claude: changelog", horas=0, modo="titulo"):
    return Item(
        id=f"id{n}",
        secao=secao,
        fonte=fonte,
        titulo=titulo,
        link=f"https://x.example/{n}",
        trecho="Trecho da fonte." if modo == "resumo" else "",
        publicado_em=AGORA - timedelta(hours=horas),
        modo=modo,
        idioma="en",
    )


@pytest.mark.parametrize(
    "titulo",
    [
        "Claude Opus 5.6 and Claude Sonnet 5.6",
        "Mistral 5. Nano and Flash",
        "Introducing Gemini Helium",
        "Lyria 4: Evolving music generation into co-production",
        "Gemini Decision 2: A frontier decision model",
        "Nano Banana 3 brings precise creative control to your images",
        "GPT-6.3 Astra in ChatGPT, Codex, and the API",
    ],
)
def test_lancamento_em_fonte_oficial(titulo):
    assert classificar(titulo, oficial=True) == "lancamento"


@pytest.mark.parametrize(
    "titulo",
    [
        "Thinking is always on in Claude Sonnet 5.6",
        "Structured outputs change on Claude Opus 5.6 and Claude Sonnet 5.6",
        "Claude Opus 5.6 and data retention",
        "Video understanding for GPT-6.3 Astra",
        "Self-serve fine-tuning API shutdown",
        "Updated Read Aloud voices and Legacy model retirement",
    ],
)
def test_mudanca_em_fonte_oficial(titulo):
    assert classificar(titulo, oficial=True) == "mudanca"


@pytest.mark.parametrize(
    "titulo",
    [
        "Projects can now message each other",
        "Introducing Claude 3D Builds, now in beta",
        "The experimental advisor in Claude Code turns off in January",
        "OpenAI Java SDK 5.0",
        "Support for Intel-based Macs ends January 15, 2027",
        "How Gemini 4 is helping scientists accelerate their research",
        "Mistral Discovery: Frontier AI in the hands of scientists",
    ],
)
def test_novidade_de_aplicativo_nao_entra(titulo):
    assert classificar(titulo, oficial=True) is None


@pytest.mark.parametrize(
    ("titulo", "tipo"),
    [
        ("Anthropic turbina Claude com modelos que entendem melhor imagens", "lancamento"),
        ("Introducing GPT‑6.3 Astra", "lancamento"),  # hífen U+2011, como no feed
        ("Welcome Qwen 4: Cutting-edge intelligence on-device", "lancamento"),
        ("Hebbia gets the right answer in 40% fewer steps with GPT-6.3", None),
        ("How Mozilla used GPT-6 Cyber to find 146 Firefox bugs", None),
        ("GPT-Ada helps physicists make progress on decades-old problems", None),
        ("Claude copia ChatGPT e agora salva senhas de sites", None),
        ("OpenAI Voyager debuts for AI-assisted chip design", None),
        ("Millennium expands access to OpenAI models and expertise", None),
        (
            "Open-source AI engine squeezes DeepSeek’s massive 552-billion-parameter AI "
            "onto a 12GB RTX 3060",
            None,
        ),
        ("Startup lança GPT-powered apps", None),
    ],
)
def test_noticia_de_outras_fontes(titulo, tipo):
    assert classificar(titulo, oficial=False) == tipo


def test_empresa_pelo_modelo_pelo_nome_ou_pela_fonte():
    assert empresa("Gemini Decision 2: A frontier decision model") == "Google"
    assert empresa("Anthropic turbina Claude com modelos") == "Anthropic"
    assert empresa("Self-serve fine-tuning API shutdown", "OpenAI: notas de versão") == "OpenAI"


def test_noticia_de_modelo_muda_de_secao_e_vira_so_titulo():
    itens = [
        _item(1, "Introducing GPT-6.3 Astra", Secao.IA, "OpenAI News", modo="resumo"),
        _item(2, "Opening an OpenAI Office in Canada", Secao.IA, "OpenAI News", modo="resumo"),
        _item(3, "Projects can now message each other"),
        _item(4, "Governo anuncia modelo da Meta para escolas", Secao.BRASIL, "Agência X"),
    ]
    movido, ia, brasil = separar_modelos(itens)
    assert (movido.id, movido.secao, movido.modo) == ("id1", Secao.MODELOS_IA, "titulo")
    assert (ia.id, ia.secao, ia.modo) == ("id2", Secao.IA, "resumo")
    assert (brasil.id, brasil.secao) == ("id4", Secao.BRASIL)


def test_selecao_lancamento_primeiro_e_no_maximo_duas_por_empresa():
    itens = [
        _item(1, "Better time estimates in Claude Opus 5.6 and Claude Sonnet 5.6", horas=1),
        _item(2, "Thinking is always on in Claude Sonnet 5.6", horas=2),
        _item(3, "Claude Opus 5.6 and Claude Sonnet 5.6", horas=3),
        _item(4, "Mistral 5. Nano and Flash", fonte="Mistral AI", horas=9),
    ]
    assert [i.id for i in selecionar(itens)] == ["id3", "id4", "id1"]


def test_o_mesmo_lancamento_em_duas_fontes_ocupa_uma_vaga():
    itens = [
        _item(1, "Introducing GPT‑6.3 Astra", fonte="OpenAI News", horas=1),
        _item(2, "GPT-6.3 Astra in ChatGPT, Codex, and the API", fonte="OpenAI: notas", horas=2),
        _item(3, "Video understanding for GPT-6.3 Astra", fonte="OpenAI: notas", horas=2),
    ]
    assert [i.id for i in selecionar(itens)] == ["id1", "id3"]


def test_no_maximo_cinco_vagas():
    titulos = ["Gemini 5", "GPT-7", "Claude Opus 6", "Mistral 6", "Grok 6", "Llama 6"]
    itens = [_item(n, f"Introducing {t}", horas=n) for n, t in enumerate(titulos)]
    assert [i.id for i in selecionar(itens)] == ["id0", "id1", "id2", "id3", "id4"]


def test_edicao_mostra_a_secao_depois_de_ia_e_nada_vai_ao_resumidor():
    class Espiao:
        recebidos: list = []

        def resumir(self, itens):
            self.recebidos += itens
            return []

    coleta = ResultadoColeta(
        itens=[
            _item(1, "Opening an OpenAI Office in Canada", Secao.IA, "OpenAI News", modo="resumo"),
            _item(2, "Introducing GPT-6.3 Astra", Secao.IA, "OpenAI News", modo="resumo"),
        ]
    )
    texto = "\n".join(gerar_edicao(coleta, Estado(), Espiao(), date(2026, 12, 22)).mensagens)
    assert texto.index("*IA*") < texto.index("*Modelos de IA*") < texto.index("GPT-6.3 Astra")
    assert [i.id for i in Espiao.recebidos] == ["id1"]  # D-010


def test_fontes_oficiais_no_modo_titulo():
    fontes = [f for f in carregar_fontes(Path("fontes/fontes.toml")) if f.secao == Secao.MODELOS_IA]
    assert len(fontes) == 4
    assert {f.modo for f in fontes} == {"titulo"}
    assert {empresa("", f.nome) for f in fontes} == {"Anthropic", "OpenAI", "Google", "Mistral"}


def test_na_semana_entra_em_tambem_na_semana():
    assert Secao.MODELOS_IA in SECOES_DA_SEMANA
    assert Secao.MODELOS_IA in SECOES_DA_LISTA


def test_lancamento_ja_entregue_nao_volta_no_dia_seguinte():
    # 11 e 12/12: as notas de versão saíram num dia e o blog no outro.
    estado = Estado()
    ontem = _item(1, "GPT-6.3 Astra in ChatGPT, Codex, and the API", fonte="OpenAI: notas")
    estado.registrar_semana([ontem], date(2026, 12, 21))
    itens = [
        _item(2, "Introducing GPT‑6.3 Astra", Secao.IA, "OpenAI News"),
        _item(3, "Video understanding for GPT-6.3 Astra", fonte="OpenAI: notas"),
        _item(4, "Introducing GPT-6.4", Secao.IA, "OpenAI News"),
    ]
    edicao = gerar_edicao(
        ResultadoColeta(itens=itens), estado, ResumidorSemResumo(), date(2026, 12, 22)
    )
    assert [i.id for i in edicao.itens] == ["id4", "id3"]


@pytest.mark.parametrize("nome", ["Tecnoblog", "Tom's Hardware", "Adrenaline"])
def test_fonte_que_publica_muito_nao_perde_noticia_de_modelo(nome):
    # 23/12: com 10 itens por fonte, a matéria do Tecnoblog sobre o Claude nem era coletada.
    [fonte] = [f for f in carregar_fontes(Path("fontes/fontes.toml")) if f.nome == nome]
    assert fonte.max_itens == 50
