"""Filtro de promoções (D-026). Títulos sintéticos inspirados nos que apareceram em 11/11."""

import pytest

from jornal_das_seis.filtros import eh_promocao, tratar_promocoes
from jornal_das_seis.modelos import Item, Secao


@pytest.mark.parametrize(
    "titulo",
    [
        "Upgrade no setup: mouses gamer sem fio em promoção na Amazon",
        "Hora de montar seu setup: selecionamos monitores em PROMOÇÃO na Amazon",
        "Promoção 11.11 da Nuuvem: jogos de PC em oferta com até 91% de desconto",
        "Use este cupom e economize no fone de ouvido",
        "Ofertas do Mercado Livre: notebooks com desconto",
    ],
)
def test_promocoes_sao_reconhecidas(titulo):
    assert eh_promocao(titulo)


@pytest.mark.parametrize(
    "titulo",
    [
        "Governo anuncia desconto de 10% na conta de luz para famílias de baixa renda",
        "Procon alerta para golpes em promoções falsas na Black Friday",
        "Amazon anuncia novo data center no Brasil",
        "Senado aprova oferta pública de ações de estatal",
    ],
)
def test_noticias_legitimas_passam(titulo):
    assert not eh_promocao(titulo)


def test_tratar_promocoes_mantem_a_ordem():
    def item(n, titulo):
        return Item(
            id=str(n),
            secao=Secao.TECNOLOGIA,
            fonte="F",
            titulo=titulo,
            link=f"https://x.example/{n}",
            trecho="",
        )

    itens = [item(1, "Notícia boa"), item(2, "Cupom de desconto na Amazon"), item(3, "Outra boa")]
    tratados = tratar_promocoes(itens)
    assert [i.id for i in tratados] == ["1", "2", "3"]  # D-042: a ordem se mantém
    assert [i.secao for i in tratados] == [Secao.TECNOLOGIA, Secao.OFERTAS, Secao.TECNOLOGIA]


# --- ampliação de 13/11: casos reais que passaram --------------------------------


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        ("Jogos de Luta para PlayStation em oferta de Black Friday", "https://x.example/games/1"),
        (
            "Black November: Notebook despenca 46% na loja",
            "https://tecnoblog.net/achados/notebook/",
        ),
        ("Fones com preço baixo", "https://x.example/ofertas/fones"),
        ("Smartwatch barato hoje", "https://x.example/deals/watch"),
        (  # caso real de 14/11: guia de compras do Tom's Hardware
            "Keyboards and keyboard accessories under $100 — budget-friendly gifts",
            "https://www.tomshardware.com/gift-guides-seasonal-sales/keyboards-under-usd100",
        ),
    ],
)
def test_promocoes_pela_expressao_ou_pela_secao_do_link(titulo, link):
    assert eh_promocao(titulo, link)


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        ("Procon alerta para golpes em promoções falsas na Black Friday", "https://x.example/n/1"),
        ("Ações da Amazon despencam 10% após balanço", "https://x.example/mercados/amazon"),
        ("Senado aprova oferta pública de ações de estatal", "https://x.example/politica/2"),
        ("Novo processador chega ao mercado", "https://www.tomshardware.com/pc-components/cpus/x"),
    ],
)
def test_noticias_legitimas_continuam_passando(titulo, link):
    assert not eh_promocao(titulo, link)


# --- 15/11: desconto em inglês ("$40 off", "25% off") -----------------------------


@pytest.mark.parametrize(
    "titulo",
    [
        "Samsung's 1TB 990 SSD drops to 19 cents per GB — grab it for $40 off",
        "This 4K monitor is 25% off today",
        "Save $1,200 off a gaming laptop",
    ],
)
def test_desconto_em_ingles_e_promocao(titulo):
    assert eh_promocao(titulo, "https://www.tomshardware.com/pc-components/x")


@pytest.mark.parametrize(
    "titulo",
    [
        "Intel cuts prices of its CPUs",
        "Stocks fall 10% after earnings",
        "Dell lays off 5% of staff",
    ],
)
def test_noticias_em_ingles_com_numeros_passam(titulo):
    assert not eh_promocao(titulo, "https://x.example/news/1")


# --- D-042 (22/11): promoção válida no Brasil vira "Ofertas"; estrangeira sai -------

TOMS = "https://www.tomshardware.com/desktops/gaming-pcs/x"


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        (  # caso real de 22/11
            "Alienware Aurora PC with RTX 5070, 32GB of RAM drops to $1,899 in Amazon Black "
            "Friday offer — Core Ultra 7 equipped PC is one of the best value prebuilt deals",
            TOMS,
        ),
        ("Save $50 on this mechanical keyboard", TOMS),
        ("£20 off a gaming headset at Amazon UK", TOMS),
        ("This €199 monitor deal is back", TOMS),
        ("This 4K monitor is 25% off today", TOMS),
        ("Smartwatch barato hoje", "https://x.example/deals/watch"),
        ("Samsung SSD for US$ 79 at Amazon", TOMS),
    ],
)
def test_promocao_estrangeira(titulo, link):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, link) == "estrangeira"


@pytest.mark.parametrize(
    "titulo",
    [
        # caso real de 20/11 (passou como notícia; agora é oferta brasileira)
        "Assine 1 mês de EA Play por menos de R$ 6 no PlayStation, Xbox e Steam",
        "Notebook X em oferta por R$ 2.999",
        "SSD em promoção no Mercado Livre",
        "Use este cupom de 10% na Shopee",
        "Upgrade no setup: mouses gamer sem fio em promoção na Amazon",
    ],
)
def test_promocao_valida_no_brasil(titulo):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, "https://www.adrenaline.com.br/games/x") == "brasil"


def test_promocao_sem_preco_nem_loja_sai():
    from jornal_das_seis.filtros import classificar_promocao

    # 27/11: "oferta de Black Friday" passou a valer como brasileira (revisão da D-042).
    assert classificar_promocao("Fones com preço baixo", "https://x.example/ofertas/fones") == (
        "sem_sinal"
    )


@pytest.mark.parametrize(
    "titulo",
    [
        "Governo anuncia desconto de 10% na conta de luz para famílias de baixa renda",
        "Procon alerta para golpes em promoções falsas na Black Friday",
        "Ações da Amazon despencam 10% após balanço",
        "Mega-Sena acumula e prêmio vai para R$ 45 milhões",
        "Polícia de SP investiga fraude de R$ 5 milhões",
        "Intel cuts prices of its CPUs",
        "Microsoft AI: Seven new world-class models at scalable price-performance",
    ],
)
def test_noticias_continuam_noticias(titulo):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, "https://x.example/n/1") == "noticia"


def test_tratar_promocoes_move_as_brasileiras_e_tira_as_outras():
    from jornal_das_seis.filtros import tratar_promocoes

    def item(n, titulo, link="https://x.example/n"):
        return Item(
            id=str(n),
            secao=Secao.COMPUTADORES,
            fonte="F",
            titulo=titulo,
            link=f"{link}/{n}",
            trecho="trecho",
            modo="resumo",
        )

    itens = [
        item(1, "Notícia boa"),
        item(2, "SSD em promoção no Mercado Livre"),
        item(3, "Save $50 on this keyboard", "https://www.tomshardware.com/x"),
        item(4, "Fones com preço baixo", "https://x.example/ofertas"),
    ]
    resultado = tratar_promocoes(itens)
    assert [i.id for i in resultado] == ["1", "2"]
    assert resultado[0].secao == Secao.COMPUTADORES and resultado[0].modo == "resumo"
    assert resultado[1].secao == Secao.OFERTAS and resultado[1].modo == "titulo"


# --- 23/11: "discounted by $50" e preço em USD no link (revisão da D-042) ------------


def test_caso_real_de_23_11_e_estrangeira():
    from jornal_das_seis.filtros import classificar_promocao

    titulo = "Corsair’s tiny Xeneon Edge PC touchscreen discounted by $50 in all five colors"
    link = (
        "https://www.tomshardware.com/pc-components/corsairs-tiny-xeneon-edge-pc-touchscreen-"
        "discounted-by-usd50-in-all-five-colors-14-5-inch-lcd-touchscreen-drops-to-usd199-99"
    )
    assert classificar_promocao(titulo, link) == "estrangeira"


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        ("Monitor discounted to $199", "https://x.example/news/1"),
        ("Gaming mouse hits lowest price ever", "https://x.example/pc/mouse-lowest-price-usd29"),
    ],
)
def test_outros_descontos_estrangeiros(titulo, link):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, link) == "estrangeira"


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        ("Nvidia stock drops 5% after earnings", "https://x.example/tech-industry/nvidia-stock"),
        ("AMD discontinues old chipset", "https://x.example/pc/amd-chipset"),
        ("Intel cuts prices of its CPUs", "https://x.example/pc/intel"),
        ("Startup raises funding", "https://x.example/business/startup-raises-usd50-million"),
    ],
)
def test_noticias_com_numeros_ou_palavras_parecidas_continuam_noticias(titulo, link):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, link) == "noticia"


# --- 24/11: "Grab … for less than $90" e "N-percent-off" no link (revisão da D-042) ---


def test_caso_real_de_24_11_e_estrangeira():
    from jornal_das_seis.filtros import classificar_promocao

    titulo = "Grab a TP-Link tri-band Wi-Fi 7 router for less than $90"
    link = (
        "https://www.tomshardware.com/networking/routers/grab-a-speedy-tp-link-tri-band-wi-fi-7-"
        "router-for-less-than-usd90-archer-be9500-router-is-55-percent-off-sports-10-gbe-wan-and-"
        "two-2-5-gbe-lan-ports"
    )
    assert classificar_promocao(titulo, link) == "estrangeira"


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        ("Snag this SSD for $59", "https://x.example/news/1"),
        ("TP-Link router for $90", "https://x.example/net/archer-router-is-55-percent-off"),
    ],
)
def test_grab_snag_e_desconto_no_link_sao_estrangeiros(titulo, link):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, link) == "estrangeira"


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        ("Startup valued at less than $1 billion", "https://x.example/business/startup"),
        ("Hackers grab data of 2 million users", "https://x.example/security/hackers"),
    ],
)
def test_less_than_e_grab_sem_preco_continuam_noticias(titulo, link):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, link) == "noticia"


# --- 25/11: sinal de oferta no título + desconto no link, sem preço nem loja ---------


def test_caso_real_de_25_11_e_estrangeira():
    from jornal_das_seis.filtros import classificar_promocao

    titulo = "Here are the best OLED gaming monitor deals you can snag for Black Friday 2026"
    link = (
        "https://www.tomshardware.com/monitors/gaming-monitors/here-are-the-best-oled-gaming-"
        "monitor-deals-you-can-snag-for-black-friday-beautiful-monitors-up-to-39-percent-off"
    )
    assert classificar_promocao(titulo, link) == "estrangeira"


def test_sinal_no_titulo_sem_desconto_no_link_continua_noticia():
    from jornal_das_seis.filtros import classificar_promocao

    titulo = "Nvidia deals with export rules in new filing"
    assert classificar_promocao(titulo, "https://x.example/tech-industry/nvidia") == "noticia"


# --- 27/11: listas de Black Friday (revisão da D-042) ------------------------------


def test_lista_estrangeira_de_black_friday_e_estrangeira():
    from jornal_das_seis.filtros import classificar_promocao

    titulo = "Best Black Friday Gaming PC Deals live"
    link = "https://www.tomshardware.com/live/news/black-friday-gaming-pc-deals-2026"
    assert classificar_promocao(titulo, link) == "estrangeira"


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        (
            "AO VIVO | As melhores ofertas da Black Friday 2026",
            "https://www.adrenaline.com.br/tech/black-friday-2026-ao-vivo/",
        ),
        ("Jogos de Luta para PlayStation em oferta de Black Friday", "https://x.example/games/1"),
    ],
)
def test_ofertas_da_black_friday_em_portugues_sao_brasileiras(titulo, link):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, link) == "brasil"


def test_lista_brasileira_de_black_friday_vai_para_ofertas():
    from jornal_das_seis.filtros import tratar_promocoes

    item = Item(
        id="1",
        secao=Secao.COMPUTADORES,
        fonte="Adrenaline",
        titulo="AO VIVO | As melhores ofertas da Black Friday 2026",
        link="https://www.adrenaline.com.br/tech/black-friday-2026-ao-vivo/",
        trecho="trecho",
        modo="resumo",
    )
    [tratado] = tratar_promocoes([item])
    assert tratado.secao == Secao.OFERTAS and tratado.modo == "titulo"


@pytest.mark.parametrize(
    "titulo",
    [
        "Black Friday deve movimentar R$ 5 bilhões, diz CNC",
        "Retailers report record Black Friday sales",
        "Procon alerta para golpes em promoções falsas na Black Friday",
    ],
)
def test_noticias_sobre_black_friday_continuam_noticias(titulo):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, "https://x.example/economia/1") == "noticia"


# --- 29/11: Cyber Monday e preço estrangeiro com data de oferta (revisão da D-042) ---


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        (  # 28/11: preço em $ e Black Friday, sem palavra de oferta nem loja
            "This Lenovo LOQ notebook with Arc B390 graphics is just $799 this Black Friday",
            "https://www.tomshardware.com/laptops/gaming-laptops/this-lenovo-loq-notebook-with-"
            "arc-b390-graphics-is-just-usd799-this-black-friday-get-a-gaming-ready-panther-lake-"
            "laptop-for-a-super-low-price",
        ),
        (  # 29/11: Cyber Monday não era reconhecido
            "Best Cyber Monday Gaming PC Deals live — the best RTX 5090, 5070, and 5060 gaming "
            "PCs, and more",
            "https://www.tomshardware.com/live/news/cyber-monday-gaming-pc-deals-2026",
        ),
    ],
)
def test_casos_reais_de_28_e_29_11_sao_estrangeiros(titulo, link):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, link) == "estrangeira"


def test_ofertas_de_cyber_monday_em_portugues_sao_brasileiras():
    from jornal_das_seis.filtros import classificar_promocao

    titulo = "Jogos em oferta na Cyber Monday"
    assert classificar_promocao(titulo, "https://x.example/games/1") == "brasil"


@pytest.mark.parametrize(
    "titulo",
    [
        "Black Friday online sales hit $11.8 billion, says Adobe",
        "Cyber Monday spending reaches $13 bn in the US",
    ],
)
def test_valores_de_mercado_com_data_de_oferta_continuam_noticias(titulo):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, "https://x.example/business/1") == "noticia"


def test_drops_by_com_preco_estrangeiro_e_estrangeira():
    # Prévia de 29/11: "drops by $2,400" (a regra só conhecia "drops to").
    from jornal_das_seis.filtros import classificar_promocao

    titulo = (
        "Top-spec Corsair RTX 5090 gaming desktop drops by $2,400 and includes free MSI monitor"
    )
    assert classificar_promocao(titulo, "https://x.example/desktops/1") == "estrangeira"


# --- 01/12: listas "Best … deals" do Tom's Hardware (revisão da D-042) ---------------


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        (
            "Best USB charger and power bank deals 2026",
            "https://www.tomshardware.com/peripherals/usb/best-usb-charger-power-bank-deals-2026",
        ),
        ("The best Black Friday TV deals", "https://x.example/tv/1"),
    ],
)
def test_listas_best_deals_sao_estrangeiras(titulo, link):
    from jornal_das_seis.filtros import classificar_promocao

    assert classificar_promocao(titulo, link) == "estrangeira"


def test_best_sem_deals_continua_noticia():
    from jornal_das_seis.filtros import classificar_promocao

    titulo = "Best Buy reports record quarterly earnings"
    assert classificar_promocao(titulo, "https://x.example/business/1") == "noticia"


# --- D-045 (16/12): alerta de oferta do Nintendo Switch 2 ----------------------------


@pytest.mark.parametrize(
    ("titulo", "link"),
    [
        (  # título real de 25/11 (Tecnoblog Achados)
            "Black Week: Nintendo Switch 2 tem uma das melhores ofertas até hoje na Amazon",
            "https://tecnoblog.net/achados/black-week-nintendo-switch-2-tem-uma-das-melhores-"
            "ofertas-ate-hoje-na-amazon/",
        ),
        ("Switch 2 em promoção no Mercado Livre com frete grátis", "https://x.example/n/1"),
    ],
)
def test_oferta_brasileira_do_console_switch2_vira_alerta(titulo, link):
    from jornal_das_seis.filtros import tratar_promocoes

    item = Item(
        id="1",
        secao=Secao.TECNOLOGIA,
        fonte="F",
        titulo=titulo,
        link=link,
        trecho="trecho",
        modo="resumo",
    )
    [tratado] = tratar_promocoes([item])
    assert tratado.secao == Secao.ALERTA and tratado.modo == "titulo"


@pytest.mark.parametrize(
    ("titulo", "secao_esperada"),
    [
        ("Jogos de Nintendo Switch 2 em oferta na Amazon", Secao.OFERTAS),
        ("Controle Pro do Switch 2 em promoção no Magalu", Secao.OFERTAS),
        ("Jogos de PlayStation em oferta por menos de R$ 25 neste Fim de Ano", Secao.OFERTAS),
        ("Kirby and the World Beyond inicia pré-venda no Nintendo Switch 2", Secao.TECNOLOGIA),
    ],
)
def test_jogos_acessorios_e_noticias_nao_viram_alerta(titulo, secao_esperada):
    from jornal_das_seis.filtros import tratar_promocoes

    item = Item(
        id="1",
        secao=Secao.TECNOLOGIA,
        fonte="F",
        titulo=titulo,
        link="https://x.example/n/1",
        trecho="trecho",
        modo="resumo",
    )
    [tratado] = tratar_promocoes([item])
    assert tratado.secao == secao_esperada


def test_oferta_estrangeira_de_switch2_continua_saindo():
    from jornal_das_seis.filtros import tratar_promocoes

    item = Item(
        id="1",
        secao=Secao.COMPUTADORES,
        fonte="F",
        titulo="Nintendo Switch 2 deals: save $50 at Amazon",
        link="https://x.example/n/1",
        trecho="trecho",
        modo="titulo",
    )
    assert tratar_promocoes([item]) == []
