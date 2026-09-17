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

## Estrutura do projeto

```text
pega_pecas/
├── pyproject.toml
├── README.md
├── scripts/
│   ├── build_appimage.sh
│   ├── build_nuitka.py
│   ├── build_linux.sh
│   ├── build_windows.bat
│   ├── nuitka_entry.py
│   ├── run.bat
│   ├── run.sh
│   └── run_dev.py
├── src/
│   └── pega_pecas/
│       ├── __init__.py
│       ├── __main__.py
│       ├── app.py
│       ├── dialogs.py
│       ├── main_window.py
│       ├── models.py
│       ├── pdf_utils.py
│       ├── platform_utils.py
│       ├── workers.py
│       └── assets/
│           ├── logo.png
│           └── logo.ico
└── tests/
    ├── test_pdf_utils.py
    ├── test_platform_utils.py
    └── test_version.py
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
python -m pip install -e ".[dev]"
```

### Windows — PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e ".[dev]"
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

## Testes

```bash
python -m pytest
```

## Build portátil para Windows

O executável Windows deve ser construído no Windows. O projeto usa **Nuitka em modo standalone**, portanto o resultado é uma pasta portátil e não exige instalação do Python no computador de destino.

Execute a partir da raiz do projeto:

```bat
scripts\build_windows.bat
```

Ou diretamente:

```bat
python scripts\build_nuitka.py
```

O script cria/reutiliza um ambiente virtual de build quando necessário e instala nele o Nuitka e as dependências do projeto. O Nuitka precisa de um compilador C; no Windows, Visual Studio 2022 Build Tools/MSVC é a opção recomendada para builds de produção.

Saída esperada:

```text
dist\Pega_Pecas\
├── Pega_Pecas.exe
└── ... dependências do bundle standalone ...
```

Para distribuir no Windows, compacte e entregue a pasta `dist\Pega_Pecas\` inteira. O usuário só precisa extrair o arquivo e executar `Pega_Pecas.exe`.

Argumentos adicionais do Nuitka podem ser informados pela variável `PEGA_PECAS_NUITKA_ARGS`. Exemplo:

```bat
set PEGA_PECAS_NUITKA_ARGS=--msvc=latest
scripts\build_windows.bat
```

## Build Linux

```bash
scripts/build_linux.sh
```

Saída esperada:

```text
dist/Pega_Pecas/Pega_Pecas
```

O build Linux também usa Nuitka standalone.

## Build AppImage

O AppImage deve ser construído em Linux:

```bash
scripts/build_appimage.sh
```

Em x86_64, a saída segue o formato:

```text
dist/Pega_Pecas-1.0-x86_64.AppImage
```

Em `aarch64`, o sufixo da arquitetura é `aarch64`.

O script:

- gera/reutiliza o bundle standalone do Nuitka;
- monta um `AppDir`;
- gera o `.desktop`, `AppRun` e ícone;
- preserva os plugins Qt incluídos no bundle;
- acrescenta os diretórios Qt6 do sistema a `QT_PLUGIN_PATH`, permitindo carregar estilos do host como Breeze quando compatíveis;
- usa `appimagetool` do `PATH`, o caminho informado por `APPIMAGETOOL` ou uma cópia baixada para o cache do projeto;
- aceita `APPIMAGE_RUNTIME_FILE` para builds offline;
- aceita `SKIP_NUITKA_BUILD=1` para reutilizar um bundle já existente.

Por exemplo:

```bash
SKIP_NUITKA_BUILD=1 scripts/build_appimage.sh
```

## Aparência nativa do Qt

O programa não força um tema visual próprio nem aplica QSS aos controles. O Qt escolhe o estilo da plataforma, de modo que a aplicação acompanhe a aparência do Windows e, no Linux, o tema Qt disponível no ambiente desktop.

No AppImage, os plugins empacotados continuam disponíveis como fallback e os diretórios Qt do sistema podem ser acrescentados aos caminhos de plugins. Isso permite utilizar estilos instalados no host, como Breeze, quando compatíveis com a versão do Qt usada pela aplicação.

## Compatibilidade de arquivos

Caminhos são manipulados com `pathlib`. A descoberta de PDFs trata a extensão sem diferenciar maiúsculas de minúsculas, portanto nomes como `processo.pdf`, `PROCESSO.PDF` e `Processo.Pdf` são aceitos tanto no Windows quanto no Linux.

Os recursos gráficos ficam dentro do pacote `pega_pecas`, funcionando em instalação editável, `site-packages` e bundles standalone do Nuitka.

## Observação sobre o programa original

O executável original usado como referência estava compilado com Nuitka e não continha o código-fonte Python. Esta implementação reproduz os fluxos observáveis em Python/PySide6 e usa bibliotecas atuais para manipulação de PDF.
