import socket

import pytest
from pytest_socket import SocketBlockedError


def test_pacote_importa():
    import jornal_das_seis  # noqa: F401


@pytest.mark.filterwarnings("ignore:A test tried to use socket")
def test_rede_bloqueada_nos_testes():
    """Garante que nenhum teste consegue acessar a rede por acidente."""
    with pytest.raises(SocketBlockedError):
        socket.socket(socket.AF_INET, socket.SOCK_STREAM)
