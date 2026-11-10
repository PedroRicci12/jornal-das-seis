"""Guarda de dados pessoais: impede que valores do .env entrem no Git.

O gitleaks reconhece *formatos* de segredo (tokens, chaves), mas não sabe que
um número de telefone ou um chat_id é seu. Aqui comparamos com os valores reais
do .env, em várias formas. A saída mostra só o NOME da variável e o local;
nunca o valor.
"""

import re
import subprocess
from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import SecretStr

from jornal_das_seis.config import Config
from jornal_das_seis.fontes import Fonte
from jornal_das_seis.log import MASCARA, variantes_url

# Variantes curtas demais dariam falso positivo em qualquer texto.
TAMANHO_MINIMO = 5

Alvos = dict[str, set[str]]
Achado = tuple[str, str]  # (variável, arquivo ou commit)
ExecutarGit = Callable[..., str]


def _variantes_de_telefone(telefone: str) -> set[str]:
    digitos = re.sub(r"\D", "", telefone)
    formas = {digitos}
    if digitos.startswith("55"):
        formas.add(digitos[2:])  # sem o código do país
    if len(digitos) >= 11:
        local = digitos[-11:]  # DDD + 9 dígitos
        ddd, inicio, fim = local[:2], local[2:7], local[7:]
        formas |= {f"{ddd} {inicio}-{fim}", f"({ddd}) {inicio}-{fim}", f"{inicio}-{fim}"}
    return formas


def alvos_da_config(config: Config) -> Alvos:
    """{NOME_DA_VARIAVEL: variantes do valor} para cada segredo preenchido."""
    alvos: Alvos = {}
    for campo in type(config).model_fields:
        valor = getattr(config, campo)
        if not isinstance(valor, SecretStr) or not valor.get_secret_value():
            continue
        segredo = valor.get_secret_value()
        variantes = variantes_url(segredo)
        if campo == "callmebot_phone":
            variantes |= _variantes_de_telefone(segredo)
        alvos[campo.upper()] = {v for v in variantes if len(v) >= TAMANHO_MINIMO}
    return alvos


def alvos_das_fontes_privadas(fontes: list[Fonte]) -> Alvos:
    """Cidades (D-009): nome, cidade e endereço de cada fonte privada, com o
    RÓTULO como chave, para a saída da guarda não revelar o nome."""
    alvos: Alvos = {}
    for fonte in fontes:
        if not fonte.privada:
            continue
        host = urlsplit(fonte.url).hostname or ""
        textos = {fonte.nome, host, host.removeprefix("www.")}
        textos = {t for t in textos if len(t) >= TAMANHO_MINIMO}
        if fonte.cidade:
            # Nome de cidade pode ser curto (3 letras). Preferimos um falso
            # positivo raro a deixar passar o nome.
            textos.add(fonte.cidade)
        alvos[fonte.rotulo_publico] = textos
    return alvos


def redigir_com_alvos(texto: str, alvos: Alvos) -> str:
    """Troca por *** todas as variantes, inclusive o telefone formatado (o
    Redator dos logs só conhece as formas cruas e URL-encoded)."""
    variantes = sorted({v for vs in alvos.values() for v in vs}, key=len, reverse=True)
    for variante in variantes:
        texto = texto.replace(variante, MASCARA)
    return texto


def procurar_em_texto(texto: str, alvos: Alvos) -> list[str]:
    return [nome for nome, variantes in alvos.items() if any(v in texto for v in variantes)]


def procurar_em_diff(diff: str, alvos: Alvos) -> list[Achado]:
    """Só linhas adicionadas (+) contam: removê-las não é vazamento novo."""
    achados: list[Achado] = []
    arquivo = "?"
    for linha in diff.splitlines():
        if linha.startswith("diff --git "):
            arquivo = linha.rsplit(" b/", 1)[-1]
        elif linha.startswith("+") and not linha.startswith("+++"):
            for nome in procurar_em_texto(linha, alvos):
                if (nome, arquivo) not in achados:
                    achados.append((nome, arquivo))
    return achados


def procurar_em_log(log: str, alvos: Alvos) -> list[Achado]:
    """Recebe a saída de `git log -p --format='COMMIT %H%n...'`. Vale para
    patches, mensagens e autores, porque tudo vem no mesmo texto."""
    achados: list[Achado] = []
    commit = "?"
    for linha in log.splitlines():
        if linha.startswith("COMMIT "):
            commit = linha.removeprefix("COMMIT ")[:8]
            continue
        for nome in procurar_em_texto(linha, alvos):
            if (nome, commit) not in achados:
                achados.append((nome, commit))
    return achados


def _git(*args: str) -> str:
    # Argumentos fixos definidos por este módulo; nenhum vem de entrada externa.
    resultado = subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
    )
    return resultado.stdout


def executar_guarda(
    modo: str, alvos: Alvos, git: ExecutarGit = _git, arquivo: Path | None = None
) -> int:
    """Modos: "staged" (pre-commit), "mensagem" (commit-msg), "historico".
    Devolve 0 se está limpo e 1 se encontrou dado pessoal."""
    if not alvos:
        print("guarda: nenhuma variável preenchida no .env, nada a conferir.")
        return 0

    if modo == "staged":
        achados = procurar_em_diff(git("diff", "--cached", "--no-color", "-U0"), alvos)
        local = "arquivo"
    elif modo == "mensagem":
        if arquivo is None:
            raise ValueError("modo 'mensagem' exige o arquivo da mensagem")
        texto = arquivo.read_text(encoding="utf-8", errors="replace")
        achados = [(nome, "mensagem do commit") for nome in procurar_em_texto(texto, alvos)]
        local = "em"
    elif modo == "historico":
        log = git("log", "--all", "-p", "--no-color", "--format=COMMIT %H%n%an %ae%n%cn %ce%n%B")
        achados = procurar_em_log(log, alvos)
        local = "commit"
    else:
        raise ValueError(f"modo desconhecido: {modo}")

    if not achados:
        print(f"guarda: nenhum dado pessoal encontrado ({modo}).")
        return 0
    print("guarda: DADO PESSOAL ENCONTRADO. Valores omitidos de propósito.")
    for nome, onde in achados:
        print(f"  - {nome} ({local}: {onde})")
    return 1
