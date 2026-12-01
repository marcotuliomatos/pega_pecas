# Pega Peças — Python / PySide6

**Pega Peças** é uma aplicação desktop multiplataforma para selecionar, extrair e dividir peças de arquivos PDF, com interface em PySide6.

O projeto usa o layout `src/`, roda em Windows e Linux e pode ser iniciado como módulo Python, instalado como comando de console ou empacotado como aplicação portátil.

## Funcionalidades

### Extração de Peças

- Leitura dos marcadores/bookmarks do PDF.
- Lista de documentos com caixas de seleção.
- Clique em um item alterna o estado de seleção correspondente.
- Seleção de todos ou nenhum documento.
- Filtro pelos primeiros ou últimos `N` documentos.
- Filtros textuais por título; vários termos são combinados por **OU**.
- O filtro de primeiros/últimos é aplicado antes dos filtros textuais.
- Opção para ignorar diferenças entre maiúsculas e minúsculas.
- Salvamento e carregamento de filtros em JSON.
- Marcação a partir de conteúdo/título encontrado no documento.
- Exportação dos documentos selecionados em um único PDF ou em PDFs separados.
- Extração de texto dos documentos selecionados.
- Processamento em lote de uma pasta usando a seleção atual como referência.
- Preservação dos marcadores pertinentes nos PDFs exportados.

### Divisão por Páginas

- Divisão de um PDF em blocos de `N` páginas.
- Processamento de arquivos individuais ou de uma pasta.

Ao salvar peças separadas ou dividir um PDF, o programa acrescenta um sufixo como ` (2)` se o nome já estiver em uso. Na exportação para um PDF único, o destino deve ser diferente do original. O resumo de lote permite consultar os arquivos que falharam.

## Estrutura do projeto

```text
pega_pecas/
├── pyproject.toml
├── README.md
├── scripts/
│   ├── build_appimage.sh
│   ├── build_windows.py
│   ├── build_linux.sh
│   ├── build_windows.bat
│   ├── windows/
│   ├── run.bat
│   ├── run.sh
│   └── run_dev.py
└── src/
    └── pega_pecas/
        ├── __init__.py
        ├── __main__.py
        ├── app.py
        ├── dialogs.py
        ├── main_window.py
        ├── models.py
        ├── pdf_utils.py
        ├── platform_utils.py
        ├── workers.py
        └── assets/
            ├── logo.png
            └── logo.ico
```

## Requisitos

- Python 3.11 ou superior.
- Windows 10/11 ou uma distribuição Linux desktop atual.

As dependências Python são declaradas em `pyproject.toml`:

- PySide6
- pypdf
- PyMuPDF

## Instalação para desenvolvimento

### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

### Windows — PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

## Execução

Depois da instalação, o comando canônico é:

```bash
python -m pega_pecas
```

A instalação também disponibiliza:

```bash
pega-pecas
```

Para executar diretamente do checkout, também podem ser usados os launchers em `scripts/` ou:

```bash
python scripts/run_dev.py
```

## Windows x64

Distribua o arquivo `dist/Pega_Pecas.exe`. Na primeira abertura, ele baixa o WinPython 3.13.18.0 Dot da release oficial, verifica o SHA-256 e instala a aplicação incorporada e as dependências Python. Essa etapa precisa de internet e de permissão para gravar em `%LOCALAPPDATA%\Pega Pecas`. O processamento de PDFs é local. As próximas aberturas da mesma versão do launcher reutilizam esse ambiente.

O launcher requer .NET Framework 4.8 no Windows. Para construí-lo, instale uv e o SDK .NET 8 ou superior e execute:

```bat
scripts\build_windows.bat
```

## Linux x86_64

Execute `scripts/build_appimage.sh` ou `scripts/build_linux.sh` em Linux com uv instalado. O build inclui no AppImage uma distribuição Python relocável e as dependências da aplicação. O arquivo gerado fica em `dist/Pega_Pecas-<versão>-x86_64.AppImage`.

No computador de destino, instale um Qt 6 compatível com Core, Gui, Widgets, as dependências dos bindings e o plugin Wayland ou X11 do desktop. O AppImage usa os plugins e o tema desse Qt. A baseline específica do AppImage usa Python 3.10 e PySide6 6.2.4. A instalação convencional do pacote usa os requisitos do `pyproject.toml`.

O empacotador pode ser indicado por `APPIMAGETOOL` e o runtime por `APPIMAGE_RUNTIME_FILE`. Quando necessário, o script baixa o appimagetool para o cache de build.

## Compatibilidade de arquivos

Caminhos são manipulados com `pathlib`. A descoberta de PDFs trata a extensão sem diferenciar maiúsculas de minúsculas, portanto nomes como `processo.pdf`, `PROCESSO.PDF` e `Processo.Pdf` são aceitos tanto no Windows quanto no Linux.

Os recursos gráficos ficam dentro do pacote `pega_pecas`, funcionando em instalação editável, `site-packages` e nos pacotes de distribuição.

## Observação sobre o programa original

O executável original usado como referência não continha o código-fonte Python. Esta implementação reproduz os fluxos observáveis em Python/PySide6 e usa bibliotecas atuais para manipulação de PDF.
