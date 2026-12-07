#!/usr/bin/env python3
"""Aplica a marca "Alarcom Suporte" ao codigo do RustDesk antes da compilacao.

Roda dentro do fluxo de compilacao, logo depois do checkout. Altera so a copia
de trabalho; nada disso e gravado no repositorio.

Entradas (variaveis de ambiente, vindas dos segredos do repositorio):
  RENDEZVOUS_SERVER  endereco do servidor de ID/relay (nome DNS)
  RS_PUB_KEY         chave publica do servidor (conteudo de id_ed25519.pub)

Cada alteracao obrigatoria confere se o trecho esperado existe. Se o codigo
original mudar e o trecho sumir, o script falha e a compilacao para, em vez de
gerar um cliente apontando para o servidor errado.
"""
import base64
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

APP_NAME = "Alarcom Suporte"
COMPANY = "Alarcom Comercio de Alarmes e Telecomunicacoes LTDA"

# Padroes embutidos no cliente.
#   default-settings : valor inicial, o usuario pode mudar
#   override-settings: valor fixo, o usuario nao consegue mudar
CUSTOM_CLIENT = {
    "app-name": APP_NAME,
    "default-settings": {
        "temporary-password-length": "8",
        "enable-check-update": "N",
        "allow-auto-update": "N",
    },
    "override-settings": {
        "approve-mode": "password",
        "direct-server": "N",
    },
}

errors = []
warnings = []


def path(*parts):
    return os.path.join(ROOT, *parts)


# No Windows o checkout pode trazer os arquivos com fim de linha CRLF.
# O texto e tratado sempre com LF e o formato original e devolvido na gravacao.
_crlf = set()


def read(rel):
    with open(path(rel), "r", encoding="utf-8", newline="") as f:
        text = f.read()
    if "\r\n" in text:
        _crlf.add(rel)
        text = text.replace("\r\n", "\n")
    return text


def write(rel, text):
    if rel in _crlf:
        text = text.replace("\n", "\r\n")
    with open(path(rel), "w", encoding="utf-8", newline="") as f:
        f.write(text)


def replace(rel, old, new, required=True, count=1):
    """Troca texto exato. count=None troca todas as ocorrencias."""
    try:
        text = read(rel)
    except FileNotFoundError:
        (errors if required else warnings).append(f"{rel}: arquivo nao encontrado")
        return
    found = text.count(old)
    if found == 0:
        if new in text:
            print(f"  ja aplicado  {rel}")
            return
        (errors if required else warnings).append(f"{rel}: trecho nao encontrado: {old[:70]!r}")
        return
    if count is not None and found != count:
        (errors if required else warnings).append(
            f"{rel}: esperava {count} ocorrencia(s) de {old[:60]!r}, achei {found}"
        )
        return
    write(rel, text.replace(old, new))
    print(f"  ok ({found}x)    {rel}: {old[:50]!r}")


def regex(rel, pattern, repl, min_count, required=True):
    text = read(rel)
    new_text, n = re.subn(pattern, repl, text)
    if n < min_count:
        (errors if required else warnings).append(
            f"{rel}: esperava ao menos {min_count} ocorrencia(s) de /{pattern}/, achei {n}"
        )
        return
    write(rel, new_text)
    print(f"  ok ({n}x)    {rel}: /{pattern[:50]}/")


def main():
    server = os.environ.get("RENDEZVOUS_SERVER", "").strip()
    key = os.environ.get("RS_PUB_KEY", "").strip()

    if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:\d{1,5})?", server):
        sys.exit("ERRO: segredo RENDEZVOUS_SERVER ausente ou invalido")
    try:
        if len(base64.b64decode(key, validate=True)) != 32:
            raise ValueError
    except Exception:
        sys.exit("ERRO: segredo RS_PUB_KEY ausente ou invalido (deve ser a chave publica em base64)")

    # O servidor e a chave tambem entram como opcoes fixas. Sem isso o aplicativo
    # se considera "em servidor publico": mostra o aviso para configurar servidor
    # proprio, limita opcoes de qualidade e aponta a tela de conta para o
    # servico do projeto original.
    CUSTOM_CLIENT["override-settings"]["custom-rendezvous-server"] = server
    CUSTOM_CLIENT["override-settings"]["key"] = key

    print("== 1. Servidor, chave e nome do aplicativo")
    cfg = "libs/hbb_common/src/config.rs"
    replace(cfg, 'pub const RENDEZVOUS_SERVERS: &[&str] = &["rs-ny.rustdesk.com"];',
            f'pub const RENDEZVOUS_SERVERS: &[&str] = &["{server}"];')
    replace(cfg, 'pub const RS_PUB_KEY: &str = "OeVuKk5nlHiXp+APNn0Y3pC1Iwpwn44JGqrQCsWqmBw=";',
            f'pub const RS_PUB_KEY: &str = "{key}";')
    replace(cfg, 'pub static ref APP_NAME: RwLock<String> = RwLock::new("RustDesk".to_owned());',
            f'pub static ref APP_NAME: RwLock<String> = RwLock::new("{APP_NAME}".to_owned());')

    print("== 2. Padroes embutidos (sem depender de arquivo externo)")
    common = "src/common.rs"
    signature_block = (
        '    const KEY: &str = "5Qbwsde3unUcJBtrx9ZkvUmwFNoExHzpryHuPUdqlWM=";\n'
        "    let Some(pk) = get_rs_pk(KEY) else {\n"
        '        log::error!("Failed to parse public key of custom client");\n'
        "        return;\n"
        "    };\n"
        "    let Ok(data) = sign::verify(&data, &pk) else {\n"
        '        log::error!("Failed to dec custom client config");\n'
        "        return;\n"
        "    };\n"
    )
    replace(common, signature_block, "")
    embedded = base64.b64encode(
        json.dumps(CUSTOM_CLIENT, separators=(",", ":")).encode("utf-8")
    ).decode("ascii")
    replace(
        common,
        "pub fn load_custom_client() {\n",
        f'const ALARCOM_CUSTOM_CLIENT: &str = "{embedded}";\n'
        "\n"
        "pub fn load_custom_client() {\n"
        "    read_custom_client(ALARCOM_CUSTOM_CLIENT);\n"
        "}\n"
        "\n"
        "#[allow(dead_code)]\n"
        "fn load_custom_client_from_file() {\n",
    )

    print("== 3. Windows: chaves de registro com espaco no nome")
    win = "src/platform/windows.rs"
    regex(win, r"reg add \{\} ", 'reg add \\\\"{}\\\\" ', 2)
    regex(
        win,
        r"(reg (?:add|delete) )(HKEY_CLASSES_ROOT\\\\\.?\{ext\}(?:\\\\[A-Za-z]+)*)(?= )",
        lambda m: m.group(1) + '\\"' + m.group(2) + '\\"',
        20,
    )
    regex(win, r"(reg (?:add|delete) )\{subkey\}(?= )",
          lambda m: m.group(1) + '\\"{subkey}\\"', 15)

    print("== 4. Textos de identificacao do executavel (nao criticos)")
    for toml in ("Cargo.toml", "libs/portable/Cargo.toml"):
        replace(toml, 'description = "RustDesk Remote Desktop"', f'description = "{APP_NAME}"', required=False)
        replace(toml, 'ProductName = "RustDesk"', f'ProductName = "{APP_NAME}"', required=False)
        replace(toml, 'FileDescription = "RustDesk Remote Desktop"', f'FileDescription = "{APP_NAME}"', required=False)
        replace(toml, 'OriginalFilename = "rustdesk.exe"', f'OriginalFilename = "{APP_NAME}.exe"', required=False)
    rc = "flutter/windows/runner/Runner.rc"
    replace(rc, '"RustDesk Remote Desktop"', f'"{APP_NAME}"', required=False, count=None)
    replace(rc, '"rustdesk.exe"', f'"{APP_NAME}.exe"', required=False, count=None)
    replace(rc, '"RustDesk"', f'"{APP_NAME}"', required=False, count=None)
    # So o nome do publicador muda. A linha de copyright do codigo original fica como esta.
    replace(rc, 'VALUE "CompanyName", "Purslane Tech Pte. Ltd."', f'VALUE "CompanyName", "{COMPANY}"', required=False)

    print("== 5. Esconder o aviso de nova versao do RustDesk (nao critico)")
    replace("flutter/lib/desktop/pages/desktop_home_page.dart",
            "updateUrl.isNotEmpty &&", "false &&", required=False)

    for w in warnings:
        print(f"AVISO: {w}")
    if errors:
        for e in errors:
            print(f"ERRO: {e}")
        sys.exit(f"Marca Alarcom NAO aplicada: {len(errors)} erro(s). Compilacao interrompida.")
    print(f"Marca aplicada: {APP_NAME} -> {server}")


if __name__ == "__main__":
    main()
