# Alarcom Suporte

Cliente de acesso remoto da Alarcom, baseado no RustDesk (licenca AGPL-3.0).

## O que este repositorio muda em relacao ao RustDesk original

- `alarcom/brand.py`: roda durante a compilacao e aplica o nome "AlarcomSuporte" (sem espaco, exigencia do instalador),
  o servidor e a chave da Alarcom e os padroes de seguranca. O servidor e a chave
  vem dos segredos `RENDEZVOUS_SERVER` e `RS_PUB_KEY` do repositorio.
- Icones do aplicativo (pasta `res/`, `flutter/assets/` e `flutter/windows/runner/resources/`).
- `.github/workflows/alarcom-build.yml`: fluxo de compilacao com disparo manual.
- `.github/workflows/flutter-build.yml`: passo "Aplicar marca Alarcom", opcao de compilar
  so o Windows e empacotamento com o nome do aplicativo.
- `.github/workflows/flutter-nightly.yml`: removida a compilacao automatica de toda noite.

## Como compilar

Aba **Actions** -> **Alarcom Suporte Build** -> **Run workflow**.
O instalador sai em **Releases**, na tag `alarcom`, com o nome `AlarcomSuporte-<versao>-x86_64.exe` (publicar no site como `AlarcomSuporte.exe`).

## Padroes embutidos

| Opcao | Valor | Pode ser alterada pelo usuario |
|---|---|---|
| Servidor de ID e chave | os da Alarcom | nao |
| Aceitar conexao | so por senha | nao |
| Acesso direto por IP | desativado | nao |
| Tamanho da senha de uso unico | 8 | sim |
| Verificacao e atualizacao automatica do RustDesk | desativadas | sim |

## Estado

- Windows 64 bits: suportado.
- MSI, Android, macOS e Linux: ainda nao adaptados a marca.
