"""Checagens locais de fidelidade do resumo (casos inventados)."""

from jornal_das_seis.fidelidade import checar_resumo

TITULO = "Senado aprova projeto que amplia vale-gás"
TRECHO = (
    "O Senado aprovou nesta terça-feira (10) o projeto que amplia o vale-gás para "
    "3,1 milhões de famílias. A proposta, relatada pela senadora Maria Fictícia, "
    "segue para sanção do presidente."
)


def test_resumo_fiel_passa():
    resumo = "Senado aprova ampliação do vale-gás para 3,1 milhões de famílias; texto vai à sanção."
    assert checar_resumo(resumo, TITULO, TRECHO, limite=150) == []


def test_numero_inventado_reprova():
    resumo = "Senado aprova vale-gás para 4,5 milhões de famílias."
    assert any("número" in m for m in checar_resumo(resumo, TITULO, TRECHO, limite=150))


def test_nome_inventado_reprova():
    resumo = "Senado aprova vale-gás com apoio de João Inventado."
    motivos = checar_resumo(resumo, TITULO, TRECHO, limite=150)
    assert any("nome" in m and "João" in m for m in motivos)


def test_nome_no_inicio_da_frase_nao_conta_como_nome_proprio():
    resumo = "Proposta amplia vale-gás e segue para sanção. Famílias serão beneficiadas."
    assert checar_resumo(resumo, TITULO, TRECHO, limite=150) == []


def test_resumo_longo_demais_reprova():
    assert any("tamanho" in m for m in checar_resumo("Senado " * 40, TITULO, TRECHO, limite=150))


def test_resumo_vazio_reprova():
    assert checar_resumo("   ", TITULO, TRECHO, limite=150) == ["resumo vazio"]


def test_numero_com_formato_diferente_ainda_bate():
    # "3.1" no resumo e "3,1" na fonte são o mesmo número
    resumo = "Vale-gás chega a 3.1 milhões de famílias."
    assert checar_resumo(resumo, TITULO, TRECHO, limite=150) == []


# --- 01/12: o Gemini troca "ê" por "ã" ("inteligãncia", "audiãncia") -------------


def test_grafia_ancia_inventada_reprova():
    motivos = checar_resumo(
        "A empresa usa inteligãncia da OpenAI.",
        "Netomi unlocks the agentic web",
        "The company uses OpenAI intelligence.",
        limite=150,
    )
    assert "grafia inválida: inteligãncia" in motivos


def test_grafia_correta_passa():
    motivos = checar_resumo(
        "A empresa usa inteligência da OpenAI.",
        "Netomi unlocks the agentic web",
        "The company uses OpenAI intelligence.",
        limite=150,
    )
    assert not any("grafia" in m for m in motivos)


def test_grafia_que_ja_esta_na_fonte_nao_e_culpa_do_resumo():
    motivos = checar_resumo(
        "Comissão promove audiãncia sobre o tema.",
        "Comissão promove audiãncia",
        "A comissão promove audiãncia pública.",
        limite=150,
    )
    assert not any("grafia" in m for m in motivos)


def test_nome_com_hifen_que_esta_na_fonte_passa():
    # 21/12: "GPT-Ada" estava na fonte, mas a normalização separava em "gpt ada".
    motivos = checar_resumo(
        "Físicos usaram o GPT-Ada em dois artigos.",
        "GPT-Ada helps physicists",
        "In two preprints, physicists describe how GPT-Ada helped them.",
        limite=150,
    )
    assert not any("GPT-Ada" in m for m in motivos)


def test_nome_traduzido_continua_reprovado():
    motivos = checar_resumo(
        "Físicos simulam o Modelo Padrão.",
        "GPT-Ada helps physicists",
        "Physicists move closer to simulating the Standard Model.",
        limite=150,
    )
    assert any("Modelo" in m or "Padrão" in m for m in motivos)
