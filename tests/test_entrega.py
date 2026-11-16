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


# --- 403 do CallMeBot: bloqueio curto -> esperar e tentar de novo (13/11) --------


class CanalComBloqueio:
    """Recusa com 403 nas tentativas listadas (contando todas as chamadas)."""

    def __init__(self, recusar_chamadas, status=403):
        self.nome = "whatsapp"
        self.limite_caracteres = 700
        self.recebidas: list[str] = []
        self._recusar = set(recusar_chamadas)
        self._status = status
        self._chamadas = 0

    def enviar(self, texto):
        self._chamadas += 1
        if self._chamadas in self._recusar:
            raise ErroDeEnvio(f"whatsapp: HTTP {self._status}", status=self._status)
        self.recebidas.append(texto)
        return ResultadoEnvio(canal=self.nome)


def test_403_espera_2_min_e_reenvia_a_mesma_parte():
    esperas: list[float] = []
    whatsapp = CanalComBloqueio(recusar_chamadas=[3])  # a 3ª chamada (parte 3) leva 403
    _, telegram, _ = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram], esperar=esperas.append)

    assert resultado.canal == "whatsapp"
    assert telegram.recebidas == []
    assert 120 in esperas  # esperou 2 min antes de reenviar
    assert len(whatsapp.recebidas) == resultado.partes  # nenhuma parte perdida ou repetida


def test_403_persistente_desiste_depois_de_2_reenvios_e_cai_no_telegram():
    esperas: list[float] = []
    whatsapp = CanalComBloqueio(recusar_chamadas=[3, 4, 5])  # parte 3 recusada 3 vezes
    _, telegram, _ = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram], esperar=esperas.append)

    assert resultado.canal == "telegram"
    assert esperas.count(120) == 2  # só 2 reenvios
    assert "falhou na parte 3/" in telegram.recebidas[0]


def test_erro_que_nao_e_bloqueio_nao_e_reenviado():
    esperas: list[float] = []
    whatsapp = CanalComBloqueio(recusar_chamadas=[3], status=500)
    _, telegram, _ = _canais()
    resultado = entregar(_blocos(), [whatsapp, telegram], esperar=esperas.append)
    assert resultado.canal == "telegram"
    assert 120 not in esperas


# --- 14/11: envio espaçado (teste de 5 min) e log de cada parte -------------------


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


def test_log_mostra_cada_reenvio_com_status_e_tentativa(caplog):
    caplog.set_level(logging.INFO, logger="jornal_das_seis.entrega")
    whatsapp = CanalComBloqueio(recusar_chamadas=[3, 4, 5])
    _, telegram, _ = _canais()
    entregar(_blocos(), [whatsapp, telegram], esperar=lambda s: None)

    reenvios = [r for r in caplog.records if "nova tentativa" in r.getMessage()]
    assert [r.levelno for r in reenvios] == [logging.WARNING] * 2
    assert reenvios[0].getMessage().startswith("whatsapp: HTTP 403 na parte 3/")
    assert reenvios[0].getMessage().endswith("nova tentativa 1/2 em 120 s")
    assert reenvios[1].getMessage().endswith("nova tentativa 2/2 em 120 s")


# --- 15/11: motivo do 403 (corpo da resposta) para diagnóstico --------------------


class CanalQueRecusaComCorpo:
    nome = "whatsapp"
    limite_caracteres = 700

    def __init__(self, recusar_chamadas):
        self._recusar = set(recusar_chamadas)
        self._chamadas = 0
        self.recebidas: list[str] = []

    def enviar(self, texto):
        self._chamadas += 1
        if self._chamadas in self._recusar:
            raise ErroDeEnvio("whatsapp: HTTP 403", detalhe="corpo do 403", status=403)
        self.recebidas.append(texto)
        return ResultadoEnvio(canal=self.nome)


def test_ao_recusar_e_chamado_em_cada_recusa_com_parte_e_erro():
    recusas = []
    whatsapp = CanalQueRecusaComCorpo(recusar_chamadas=[3, 4, 5])
    _, telegram, _ = _canais()
    entregar(
        _blocos(),
        [whatsapp, telegram],
        esperar=lambda s: None,
        ao_recusar=lambda canal, parte, erro: recusas.append((canal, parte, erro.detalhe)),
    )
    assert len(recusas) == 3  # o 403 e os 2 reenvios
    assert all(
        c == "whatsapp" and p.startswith("3/") and d == "corpo do 403" for c, p, d in recusas
    )


def test_sem_ao_recusar_a_entrega_funciona_igual():
    whatsapp = CanalQueRecusaComCorpo(recusar_chamadas=[3])
    resultado = entregar(_blocos(), [whatsapp], esperar=lambda s: None)
    assert resultado.canal == "whatsapp"


# --- D-035: compacta no WhatsApp + completa sempre no Telegram (16/11) ----------


def _edicao_dupla():
    from datetime import UTC, datetime

    from jornal_das_seis.edicao import Edicao
    from jornal_das_seis.modelos import Item, Secao

    def item(n):
        return Item(
            id=f"id{n}",
            secao=Secao.IA,
            fonte="F",
            titulo=f"Notícia {n}",
            link=f"https://x.example/{n}",
            trecho="",
            publicado_em=datetime(2026, 11, 16, tzinfo=UTC),
        )

    itens = [item(1), item(2), item(3)]
    return Edicao(
        mensagens=[],
        itens=itens,
        blocos=_blocos(12),
        blocos_whatsapp=[Bloco("*Jornal das Seis* · compacta"), Bloco("📲 _No Telegram: +2_")],
        itens_whatsapp=itens[:1],
    )


def test_whatsapp_ok_recebe_a_compacta_e_o_telegram_a_completa_sem_aviso():
    from jornal_das_seis.entrega import entregar_edicao

    whatsapp, telegram, email = _canais()
    r = entregar_edicao(_edicao_dupla(), [whatsapp, telegram, email], esperar=lambda s: None)

    assert whatsapp.recebidas == ["*Jornal das Seis* · compacta\n\n📲 _No Telegram: +2_"]
    assert r.compacta is not None and r.completa is not None
    assert r.completa.canal == "telegram"
    assert "⚠️" not in telegram.recebidas[0]
    assert "https://x.example/11" in "\n".join(telegram.recebidas)  # edição inteira
    assert email.recebidas == []
    assert r.falhas == []


def test_whatsapp_falha_e_o_telegram_recebe_a_completa_com_aviso():
    from jornal_das_seis.entrega import entregar_edicao

    whatsapp, telegram, email = _canais(whatsapp=1)
    r = entregar_edicao(_edicao_dupla(), [whatsapp, telegram, email], esperar=lambda s: None)

    assert r.compacta is None
    assert telegram.recebidas[0].startswith("⚠️ WhatsApp falhou na parte 1/1")
    assert [t.canal for t in r.falhas] == ["whatsapp"]


def test_telegram_falha_e_o_email_recebe_a_completa():
    from jornal_das_seis.entrega import entregar_edicao

    whatsapp, telegram, email = _canais(telegram=1)
    r = entregar_edicao(_edicao_dupla(), [whatsapp, telegram, email], esperar=lambda s: None)

    assert r.compacta is not None and r.completa.canal == "email"
    assert "Telegram falhou na parte 1/" in email.recebidas[0]
    assert "WhatsApp" not in email.recebidas[0].split("\n")[0]  # o WhatsApp não falhou


def test_sem_whatsapp_na_lista_a_completa_segue_a_reserva():
    from jornal_das_seis.entrega import entregar_edicao

    _, telegram, email = _canais()
    r = entregar_edicao(
        _edicao_dupla(), [telegram, email], nomes=["telegram", "email"], esperar=lambda s: None
    )
    assert r.compacta is None and r.completa.canal == "telegram"


def test_estado_registra_tudo_quando_a_completa_chega(tmp_path):
    from datetime import date

    from jornal_das_seis.entrega import entregar_e_registrar
    from jornal_das_seis.estado import Estado

    caminho = tmp_path / "enviados.json"
    entregar_e_registrar(
        _edicao_dupla(), list(_canais()), caminho, date(2026, 11, 16), esperar=lambda s: None
    )
    assert set(Estado.carregar(caminho).links) == {"id1", "id2", "id3"}


def test_estado_registra_so_a_compacta_quando_so_ela_chega(tmp_path):
    from datetime import date

    from jornal_das_seis.entrega import entregar_e_registrar
    from jornal_das_seis.estado import Estado

    caminho = tmp_path / "enviados.json"
    entregar_e_registrar(
        _edicao_dupla(),
        list(_canais(telegram=1, email=1)),
        caminho,
        date(2026, 11, 16),
        esperar=lambda s: None,
    )
    assert set(Estado.carregar(caminho).links) == {"id1"}  # o resto volta amanhã
