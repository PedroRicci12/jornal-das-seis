"""Estado dos itens já enviados (D-021): só hashes e datas, poda de 30 dias."""

from datetime import date

import pytest

from jornal_das_seis.estado import ErroEstado, Estado
from jornal_das_seis.modelos import Item, Secao

HOJE = date(2026, 11, 11)


def _item(n: int, titulo: str = "Prefeitura de Vila Inventada inaugura praça") -> Item:
    return Item(
        id=f"id{n:04d}",
        secao=Secao.CIDADES,
        fonte="Prefeitura de Vila Inventada",
        titulo=titulo,
        link=f"https://vilainventada.example/noticia/{n}",
        trecho="",
    )


def test_arquivo_ausente_e_estado_vazio(tmp_path):
    estado = Estado.carregar(tmp_path / "nao-existe.json")
    assert estado.links == {} and estado.titulos == {}


def test_json_corrompido_da_erro_claro(tmp_path):
    arquivo = tmp_path / "enviados.json"
    arquivo.write_text("{isto não é json", encoding="utf-8")
    with pytest.raises(ErroEstado, match="estado corrompido"):
        Estado.carregar(arquivo)


def test_registrar_salvar_e_carregar(tmp_path):
    arquivo = tmp_path / "sub" / "enviados.json"
    estado = Estado()
    estado.registrar([_item(1), _item(2, "Outro título")], HOJE)
    estado.salvar(arquivo)

    lido = Estado.carregar(arquivo)
    assert lido.ja_enviado(_item(1))
    assert lido.ja_enviado(_item(99, "Outro título"))  # mesmo título, outro link
    assert not lido.ja_enviado(_item(3, "Título inédito"))


def test_arquivo_gravado_nao_tem_titulo_nem_link(tmp_path):
    # Privacidade: um título municipal revelaria a cidade (D-009/D-021).
    arquivo = tmp_path / "enviados.json"
    estado = Estado()
    estado.registrar([_item(1)], HOJE)
    estado.salvar(arquivo)

    conteudo = arquivo.read_text(encoding="utf-8")
    for proibido in ("Vila Inventada", "vilainventada", "praça", "inaugura", "https://"):
        assert proibido not in conteudo


def test_poda_remove_registros_com_mais_de_30_dias():
    estado = Estado()
    estado.registrar([_item(1)], date(2026, 10, 11))  # 31 dias antes
    estado.registrar([_item(2, "Recente")], date(2026, 10, 13))  # 29 dias antes
    estado.podar(HOJE)
    assert not estado.ja_enviado(_item(1))
    assert estado.ja_enviado(_item(2, "Recente"))


# --- D-037: uma edição por dia (workflow com execução de reserva) -------------------


def test_ultima_edicao_e_gravada_e_carregada(tmp_path):
    caminho = tmp_path / "enviados.json"
    estado = Estado()
    assert not estado.ja_saiu_hoje(HOJE)
    estado.ultima_edicao = HOJE
    estado.salvar(caminho)

    carregado = Estado.carregar(caminho)
    assert carregado.ultima_edicao == HOJE
    assert carregado.ja_saiu_hoje(HOJE)
    assert not carregado.ja_saiu_hoje(date(2026, 11, 12))


def test_arquivo_antigo_sem_ultima_edicao_continua_valido(tmp_path):
    caminho = tmp_path / "enviados.json"
    caminho.write_text('{"links": {"a": "2026-11-10"}, "titulos": {}}\n', encoding="utf-8")
    estado = Estado.carregar(caminho)
    assert estado.ultima_edicao is None and not estado.ja_saiu_hoje(HOJE)
