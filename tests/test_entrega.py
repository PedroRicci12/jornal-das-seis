"""Entrega com reserva automática (D-029, D-031, D-032). Canais falsos, sem rede."""

import logging

import pytest

from jornal_das_seis.canais.base import ErroDeEnvio, ResultadoEnvio
from jornal_das_seis.entrega import ErroEntrega, entregar
from jornal_das_seis.montagem import Bloco


class CanalFalso:
    def __init__(self, nome, limite, falha_na_parte=None, motivo="HTTP 500"):
        self.nome = nome
        self.limite_caracteres = limite
        self.recebidas: list[str] = []
        self._falha = falha_na_parte
        self._motivo = motivo

    def enviar(self, texto):
        if self._falha is not None and len(self.recebidas) + 1 == self._falha:
            raise ErroDeEnvio(f"{self.nome}: {self._motivo}")
        self.recebidas.append(texto)
        return ResultadoEnvio(canal=self.nome)


def _blocos(n=12):
    blocos = [Bloco("*Jornal das Seis* · qui, 12/11/2026"), Bloco("*IA*", cabecalho=True)]
    for i in range(n):
        blocos.append(
            Bloco(f"• *Título {i} & <cia>*\n" + "texto " * 18 + f"\nhttps://x.example/{i}")
        )
    return blocos


def _canais(**falhas):
    return [
        CanalFalso("whatsapp", 700, falhas.get("whatsapp")),
        CanalFalso("telegram", 4096, falhas.get("telegram")),
        CanalFalso("email", None, falhas.get("email")),
    ]


def test_whatsapp_entrega_tudo_com_intervalo_e_reservas_nao_sao_chamadas():
    esperas: list[float] = []
    whatsapp, telegram, email = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram, email], esperar=esperas.append)

    assert resultado.canal == "whatsapp"
    assert resultado.partes == len(whatsapp.recebidas) > 1
    assert all(len(m) <= 700 for m in whatsapp.recebidas)
    # D-031 revisada: 30 s (a 1ª edição real levou HTTP 403 na 8ª mensagem com 10 s)
    assert esperas == [30] * (len(whatsapp.recebidas) - 1)  # entre partes, não depois da última
    assert telegram.recebidas == [] and email.recebidas == []


def test_falha_no_meio_manda_a_edicao_inteira_pelo_telegram_com_aviso():
    whatsapp, telegram, email = _canais(whatsapp=3)
    resultado = entregar(_blocos(), [whatsapp, telegram, email], esperar=lambda s: None)

    assert resultado.canal == "telegram"
    assert len(whatsapp.recebidas) == 2  # as 2 primeiras chegaram, a 3ª falhou
    texto = "\n".join(telegram.recebidas)
    assert telegram.recebidas[0].startswith("⚠️ WhatsApp falhou na parte 3/")
    assert "whatsapp: HTTP 500" in telegram.recebidas[0]
    for i in range(12):  # edição INTEIRA, inclusive o que já tinha chegado
        assert f"https://x.example/{i}" in texto
    assert email.recebidas == []
    [t] = [t for t in resultado.tentativas if t.canal == "whatsapp"]
    assert not t.ok and t.partes_enviadas == 2


def test_telegram_recebe_html_e_menos_mensagens():
    whatsapp, telegram, _ = _canais(whatsapp=1)
    entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None)

    assert all(len(m) <= 4096 for m in telegram.recebidas)
    texto = "\n".join(telegram.recebidas)
    assert "<b>Jornal das Seis</b>" in texto
    assert "&amp; &lt;cia&gt;" in texto  # escapado
    assert "*" not in texto


def test_intervalo_do_telegram_e_1_segundo():
    esperas: list[float] = []
    whatsapp, telegram, _ = _canais(whatsapp=1)
    entregar(_blocos(40), [whatsapp, telegram], esperar=esperas.append)
    assert len(telegram.recebidas) > 1
    assert esperas == [1] * (len(telegram.recebidas) - 1)


def test_whatsapp_e_telegram_falham_e_o_email_recebe_tudo_numa_mensagem():
    whatsapp, telegram, email = _canais(whatsapp=1, telegram=1)
    resultado = entregar(_blocos(), [whatsapp, telegram, email], esperar=lambda s: None)

    assert resultado.canal == "email"
    [mensagem] = email.recebidas
    assert "WhatsApp falhou" in mensagem and "Telegram falhou" in mensagem
    assert all(f"https://x.example/{i}" in mensagem for i in range(12))


def test_canal_nao_configurado_conta_como_falha():
    _, telegram, _ = _canais()
    resultado = entregar(
        _blocos(), [None, telegram], nomes=["whatsapp", "telegram"], esperar=lambda s: None
    )
    assert resultado.canal == "telegram"
    assert resultado.tentativas[0].motivo == "não configurado"
    assert "WhatsApp não configurado" in telegram.recebidas[0]


def test_todos_falham_levanta_erro_com_as_tentativas():
    whatsapp, telegram, email = _canais(whatsapp=1, telegram=1, email=1)
    with pytest.raises(ErroEntrega) as exc:
        entregar(_blocos(), [whatsapp, telegram, email], esperar=lambda s: None)
    assert [t.canal for t in exc.value.tentativas] == ["whatsapp", "telegram", "email"]
    assert all(not t.ok for t in exc.value.tentativas)


# --- estado: só depois de uma entrega bem-sucedida (D-021) --------------------


def _edicao():
    from datetime import UTC, datetime

    from jornal_das_seis.edicao import Edicao
    from jornal_das_seis.modelos import Item, Secao

    item = Item(
        id="id1",
        secao=Secao.IA,
        fonte="F",
        titulo="Notícia",
        link="https://x.example/1",
        trecho="",
        publicado_em=datetime(2026, 11, 12, tzinfo=UTC),
    )
    return Edicao(mensagens=[], itens=[item], blocos=_blocos(2))


def test_estado_e_gravado_quando_a_entrega_da_certo(tmp_path):
    from datetime import date

    from jornal_das_seis.entrega import entregar_e_registrar
    from jornal_das_seis.estado import Estado

    caminho = tmp_path / "enviados.json"
    whatsapp, telegram, email = _canais()
    entregar_e_registrar(
        _edicao(), [whatsapp, telegram, email], caminho, date(2026, 11, 12), esperar=lambda s: None
    )
    assert Estado.carregar(caminho).links == {"id1": date(2026, 11, 12)}


def test_estado_nao_muda_quando_todos_os_canais_falham(tmp_path):
    from datetime import date

    from jornal_das_seis.entrega import entregar_e_registrar
    from jornal_das_seis.estado import Estado

    caminho = tmp_path / "enviados.json"
    anterior = Estado()
    anterior.registrar([], date(2026, 11, 11))
    anterior.salvar(caminho)
    antes = caminho.read_text(encoding="utf-8")

    with pytest.raises(ErroEntrega):
        entregar_e_registrar(
            _edicao(),
            list(_canais(whatsapp=1, telegram=1, email=1)),
            caminho,
            date(2026, 11, 12),
            esperar=lambda s: None,
        )
    assert caminho.read_text(encoding="utf-8") == antes


def test_canais_de_entrega_respeitam_configuracao_e_pular_whatsapp():
    import httpx
    from pydantic import SecretStr

    from jornal_das_seis.config import Config
    from jornal_das_seis.envio import canais_de_entrega

    s = SecretStr
    so_telegram = Config(_env_file=None, telegram_bot_token=s("t"), telegram_chat_id=s("c"))
    with httpx.Client() as cliente:
        canais, nomes = canais_de_entrega(so_telegram, cliente, "assunto")
        assert nomes == ["whatsapp", "telegram", "email"]
        assert canais[0] is None and canais[1].nome == "telegram" and canais[2] is None

        completo = Config(
            _env_file=None,
            callmebot_phone=s("p"),
            callmebot_apikey=s("k"),
            telegram_bot_token=s("t"),
            telegram_chat_id=s("c"),
            email_remetente=s("a@example.com"),
            email_senha_app=s("x"),
            email_destino=s("b@example.com"),
        )
        canais, nomes = canais_de_entrega(completo, cliente, "assunto", pular_whatsapp=True)
        assert nomes == ["telegram", "email"] and [c.nome for c in canais] == ["telegram", "email"]


# --- D-036: 403 do CallMeBot = conteúdo barrado -> pula a parte e segue (18/11) ----


class CanalComBloqueio:
    """Recusa as chamadas listadas (contando todas) com o status dado; None = rede."""

    def __init__(self, recusar_chamadas, status=403, nome="whatsapp", limite=700):
        self.nome = nome
        self.limite_caracteres = limite
        self.recebidas: list[str] = []
        self._recusar = set(recusar_chamadas)
        self._status = status
        self._chamadas = 0

    def enviar(self, texto):
        self._chamadas += 1
        if self._chamadas in self._recusar:
            if self._status is None:
                raise ErroDeEnvio(f"{self.nome}: falha de rede (ReadError)")
            raise ErroDeEnvio(
                f"{self.nome}: HTTP {self._status}", detalhe="corpo", status=self._status
            )
        self.recebidas.append(texto)
        return ResultadoEnvio(canal=self.nome)


def _partes_whatsapp():
    from jornal_das_seis.montagem import dividir_mensagens

    return dividir_mensagens(_blocos(), 700)


def test_403_pula_a_parte_segue_e_o_telegram_recebe_a_completa_com_aviso():
    esperas: list[float] = []
    partes = _partes_whatsapp()
    whatsapp = CanalComBloqueio(recusar_chamadas=[2])
    _, telegram, email = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram, email], esperar=esperas.append)

    # Todas as outras partes chegaram ao WhatsApp, na ordem e sem a 2ª
    assert whatsapp.recebidas == [p for k, p in enumerate(partes, start=1) if k != 2]
    assert 120 not in esperas  # nenhum reenvio do mesmo texto
    assert resultado.canal == "telegram"
    aviso = telegram.recebidas[0].split("\n")[0]
    assert aviso == (
        f"⚠️ WhatsApp recusou a parte 2/{len(partes)} (whatsapp: HTTP 403). Edição completa abaixo."
    )
    assert "https://x.example/11" in "\n".join(telegram.recebidas)
    assert email.recebidas == []
    [t] = [t for t in resultado.tentativas if t.canal == "whatsapp"]
    assert not t.ok and t.recusadas == (2,) and t.partes_enviadas == len(partes) - 1


def test_varias_partes_recusadas_aparecem_no_aviso():
    partes = _partes_whatsapp()
    whatsapp = CanalComBloqueio(recusar_chamadas=[1, 3])
    _, telegram, _ = _canais()
    entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None)
    assert telegram.recebidas[0].startswith(
        f"⚠️ WhatsApp recusou as partes 1 e 3 de {len(partes)} (whatsapp: HTTP 403)"
    )


def test_todas_as_partes_recusadas_contam_como_falha_e_vao_para_a_reserva():
    partes = _partes_whatsapp()
    whatsapp = CanalComBloqueio(recusar_chamadas=range(1, len(partes) + 1))
    _, telegram, _ = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None)
    assert whatsapp.recebidas == []
    assert resultado.canal == "telegram" and not resultado.parcial


def test_erro_de_rede_no_whatsapp_para_e_vai_para_a_reserva():
    whatsapp = CanalComBloqueio(recusar_chamadas=[3], status=None)
    _, telegram, _ = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None)
    assert len(whatsapp.recebidas) == 2  # parou na 3ª
    assert resultado.canal == "telegram"
    assert telegram.recebidas[0].startswith("⚠️ WhatsApp falhou na parte 3/")


def test_outro_status_no_whatsapp_tambem_para_sem_pular():
    whatsapp = CanalComBloqueio(recusar_chamadas=[3], status=500)
    _, telegram, _ = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None)
    assert len(whatsapp.recebidas) == 2
    assert resultado.canal == "telegram"


def test_so_o_whatsapp_parcial_chegou_e_a_entrega_conta_como_parcial():
    whatsapp = CanalComBloqueio(recusar_chamadas=[2])
    _, telegram, email = _canais(telegram=1, email=1)
    resultado = entregar(_blocos(), [whatsapp, telegram, email], esperar=lambda s: None)
    assert resultado.canal == "whatsapp" and resultado.parcial
    assert resultado.partes == len(whatsapp.recebidas)


def test_403_no_telegram_nao_e_pulado():
    whatsapp, _, email = _canais(whatsapp=1)
    telegram = CanalComBloqueio(recusar_chamadas=[1], nome="telegram", limite=4096)
    resultado = entregar(_blocos(40), [whatsapp, telegram, email], esperar=lambda s: None)
    assert telegram.recebidas == []
    assert resultado.canal == "email"


# --- 18/11: erro de rede no Telegram -> 1 nova tentativa em 5 s ------------------


def test_erro_de_rede_no_telegram_tenta_de_novo_uma_vez():
    esperas: list[float] = []
    whatsapp, _, email = _canais(whatsapp=1)
    telegram = CanalComBloqueio(recusar_chamadas=[2], status=None, nome="telegram", limite=4096)
    resultado = entregar(_blocos(40), [whatsapp, telegram, email], esperar=esperas.append)
    assert resultado.canal == "telegram"
    assert 5 in esperas
    assert email.recebidas == []


def test_erro_de_rede_persistente_no_telegram_cai_no_email():
    whatsapp, _, email = _canais(whatsapp=1)
    telegram = CanalComBloqueio(recusar_chamadas=[1, 2], status=None, nome="telegram", limite=4096)
    resultado = entregar(_blocos(), [whatsapp, telegram, email], esperar=lambda s: None)
    assert resultado.canal == "email"
    assert "Telegram falhou na parte 1/" in email.recebidas[0]


# --- 14/11: intervalo ajustável e log de cada parte -------------------------------


def test_intervalo_informado_vale_so_para_o_whatsapp():
    esperas: list[float] = []
    whatsapp, telegram, _ = _canais()
    entregar(_blocos(), [whatsapp, telegram], esperar=esperas.append, intervalos={"whatsapp": 300})
    assert esperas == [300] * (len(whatsapp.recebidas) - 1)

    esperas.clear()
    whatsapp, telegram, _ = _canais(whatsapp=1)
    entregar(_blocos(), [whatsapp, telegram], esperar=esperas.append, intervalos={"whatsapp": 300})
    assert esperas == [1] * (len(telegram.recebidas) - 1)  # o Telegram continua com 1 s


def test_log_mostra_cada_parte_aceita_sem_o_texto(caplog):
    caplog.set_level(logging.INFO, logger="jornal_das_seis.entrega")
    whatsapp, _, _ = _canais()
    resultado = entregar(_blocos(), [whatsapp], esperar=lambda s: None)

    total = resultado.partes
    aceitas = [r.getMessage() for r in caplog.records if "aceita" in r.getMessage()]
    assert aceitas == [f"whatsapp: parte {k}/{total} aceita" for k in range(1, total + 1)]
    assert "x.example" not in caplog.text and "Título" not in caplog.text


def test_log_mostra_a_parte_pulada_sem_o_texto(caplog):
    caplog.set_level(logging.INFO, logger="jornal_das_seis.entrega")
    whatsapp = CanalComBloqueio(recusar_chamadas=[3])
    _, telegram, _ = _canais()
    entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None)

    [pulada] = [r for r in caplog.records if "pulada" in r.getMessage()]
    assert pulada.levelno == logging.WARNING
    assert pulada.getMessage().startswith("whatsapp: HTTP 403 na parte 3/")
    assert pulada.getMessage().endswith("parte pulada (conteúdo barrado)")
    assert "x.example" not in caplog.text and "Título" not in caplog.text


# --- diagnóstico: cada recusa chega ao ao_recusar, com o texto recusado -----------


def test_ao_recusar_recebe_canal_parte_erro_e_texto():
    recusas = []
    partes = _partes_whatsapp()
    whatsapp = CanalComBloqueio(recusar_chamadas=[3])
    _, telegram, _ = _canais()
    entregar(
        _blocos(),
        [whatsapp, telegram],
        esperar=lambda s: None,
        ao_recusar=lambda canal, parte, erro, texto: recusas.append((canal, parte, erro, texto)),
    )
    [(canal, parte, erro, texto)] = recusas
    assert canal == "whatsapp" and parte == f"3/{len(partes)}"
    assert erro.detalhe == "corpo" and texto == partes[2]


def test_sem_ao_recusar_a_entrega_funciona_igual():
    whatsapp = CanalComBloqueio(recusar_chamadas=[3])
    _, telegram, _ = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None)
    assert resultado.canal == "telegram"


# --- estado (D-036): registra tudo sempre que algo chegou --------------------------


def _edicao_tres():
    from datetime import UTC, datetime

    from jornal_das_seis.edicao import Edicao
    from jornal_das_seis.modelos import Item, Secao

    itens = [
        Item(
            id=f"id{n}",
            secao=Secao.IA,
            fonte="F",
            titulo=f"Notícia {n}",
            link=f"https://x.example/{n}",
            trecho="",
            publicado_em=datetime(2026, 11, 18, tzinfo=UTC),
        )
        for n in (1, 2, 3)
    ]
    return Edicao(mensagens=[], itens=itens, blocos=_blocos(12))


@pytest.mark.parametrize(
    ("whatsapp", "falhas"),
    [
        (lambda: CanalFalso("whatsapp", 700), {}),  # WhatsApp completo
        (lambda: CanalComBloqueio(recusar_chamadas=[2]), {}),  # parte pulada + Telegram
        (lambda: CanalComBloqueio(recusar_chamadas=[2]), {"telegram": 1, "email": 1}),  # só parcial
    ],
)
def test_estado_registra_todos_os_itens_quando_algo_chegou(tmp_path, whatsapp, falhas):
    from datetime import date

    from jornal_das_seis.entrega import entregar_e_registrar
    from jornal_das_seis.estado import Estado

    caminho = tmp_path / "enviados.json"
    _, telegram, email = _canais(**falhas)
    entregar_e_registrar(
        _edicao_tres(),
        [whatsapp(), telegram, email],
        caminho,
        date(2026, 11, 18),
        esperar=lambda s: None,
    )
    assert set(Estado.carregar(caminho).links) == {"id1", "id2", "id3"}


def test_entrega_grava_a_data_da_ultima_edicao(tmp_path):
    from datetime import date

    from jornal_das_seis.entrega import entregar_e_registrar
    from jornal_das_seis.estado import Estado

    caminho = tmp_path / "enviados.json"
    entregar_e_registrar(
        _edicao_tres(), list(_canais()), caminho, date(2026, 11, 19), esperar=lambda s: None
    )
    assert Estado.carregar(caminho).ultima_edicao == date(2026, 11, 19)


# --- D-038: HTTP 210 do CallMeBot = parte aceita na fila -----------------------------


class CanalComFila:
    """WhatsApp falso que põe na fila (210) as chamadas listadas."""

    nome = "whatsapp"
    limite_caracteres = 700

    def __init__(self, fila_nas_chamadas):
        self._fila = set(fila_nas_chamadas)
        self._chamadas = 0
        self.recebidas: list[str] = []

    def enviar(self, texto):
        self._chamadas += 1
        self.recebidas.append(texto)
        return ResultadoEnvio(canal=self.nome, na_fila=self._chamadas in self._fila)


def test_parte_na_fila_chega_no_whatsapp_e_o_telegram_recebe_a_completa_com_aviso(caplog):
    """Sondas de 18/11: uma mensagem com 210 só chegou ~17 h depois, no envio
    seguinte. O WhatsApp segue com tudo e o Telegram recebe a completa com aviso."""
    caplog.set_level(logging.INFO, logger="jornal_das_seis.entrega")
    partes = _partes_whatsapp()
    whatsapp = CanalComFila(fila_nas_chamadas=[2, 3])
    _, telegram, email = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram, email], esperar=lambda s: None)

    assert len(whatsapp.recebidas) == len(partes)  # nenhuma parte pulada
    assert resultado.canal == "telegram" and resultado.na_fila == 2
    aviso = telegram.recebidas[0].split(chr(10))[0]
    assert aviso == (
        f"⚠️ WhatsApp: as partes 2 e 3 de {len(partes)} ficaram na fila do CallMeBot "
        "(HTTP 210) e podem chegar atrasadas. Edição completa abaixo."
    )
    assert email.recebidas == []
    na_fila = [
        r.getMessage() for r in caplog.records if "na fila do CallMeBot, HTTP" in r.getMessage()
    ]
    assert na_fila[0].startswith("whatsapp: parte 2/")
    assert len(na_fila) == 2


def test_uma_parte_na_fila_tem_aviso_no_singular():
    partes = _partes_whatsapp()
    _, telegram, _ = _canais()
    entregar(_blocos(), [CanalComFila([2]), telegram], esperar=lambda s: None)
    assert telegram.recebidas[0].startswith(
        f"⚠️ WhatsApp: a parte 2/{len(partes)} ficou na fila do CallMeBot (HTTP 210)"
    )


def test_fila_e_parte_recusada_aparecem_juntas_no_aviso():
    class FilaERecusa(CanalComFila):
        def enviar(self, texto):
            if self._chamadas + 1 == 3:
                self._chamadas += 1
                raise ErroDeEnvio("whatsapp: HTTP 403", status=403)
            return super().enviar(texto)

    partes = _partes_whatsapp()
    _, telegram, _ = _canais()
    entregar(_blocos(), [FilaERecusa([2]), telegram], esperar=lambda s: None)
    aviso = telegram.recebidas[0].split(chr(10))[0]
    assert f"recusou a parte 3/{len(partes)}" in aviso
    assert f"a parte 2/{len(partes)} ficou na fila" in aviso


def test_fila_sem_reserva_disponivel_conta_como_entrega_parcial_do_whatsapp(tmp_path):
    from datetime import date

    from jornal_das_seis.entrega import entregar_e_registrar
    from jornal_das_seis.estado import Estado

    caminho = tmp_path / "enviados.json"
    _, telegram, email = _canais(telegram=1, email=1)
    resultado = entregar_e_registrar(
        _edicao_tres(),
        [CanalComFila([2]), telegram, email],
        caminho,
        date(2026, 11, 19),
        esperar=lambda s: None,
    )
    assert resultado.canal == "whatsapp" and resultado.parcial and resultado.na_fila == 1
    assert set(Estado.carregar(caminho).links) == {"id1", "id2", "id3"}


def test_sem_fila_na_fila_e_zero():
    whatsapp, telegram, _ = _canais()
    assert entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None).na_fila == 0


def test_whatsapp_sem_cota_leva_a_edicao_completa_ao_telegram_com_aviso():
    # D-043 (25/11): o CallMeBot zerou e respondeu 200 com "Message not sent".
    motivo = "sem cota no CallMeBot (mensagem não enviada)"
    whatsapp = CanalFalso("whatsapp", 700, falha_na_parte=2, motivo=motivo)
    _, telegram, email = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram, email], esperar=lambda s: None)

    assert resultado.canal == "telegram"
    assert len(whatsapp.recebidas) == 1
    assert telegram.recebidas[0].startswith("⚠️ WhatsApp falhou na parte 2/")
    assert motivo in telegram.recebidas[0]
    texto = "\n".join(telegram.recebidas)
    for i in range(12):
        assert f"https://x.example/{i}" in texto
    assert email.recebidas == []
