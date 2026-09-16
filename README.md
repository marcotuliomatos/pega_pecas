# Pinça Peças — Python / PySide6

Reimplementação multiplataforma do **Pinça Peças v2.0**, organizada como um projeto Python moderno em **src layout**.

O aplicativo roda em **Windows** e **Linux** e mantém os três fluxos principais do programa original:

- Extração por Peças usando marcadores/bookmarks do PDF.
- Divisão por Páginas.
- Extração por Atos Recentes.

Também inclui filtros em JSON, preview com zoom, extração de texto, processamento em lote, progresso/cancelamento e preservação de bookmarks nos PDFs exportados.

## Estrutura do projeto

```text
Pinca_Pecas_PySide6/
├── pyproject.toml
├── README.md
├── run.bat
├── run.sh
├── build_windows.bat
├── build_linux.sh
├── scripts/
│   ├── build_executable.py
│   ├── pyinstaller_entry.py
│   └── run_dev.py
├── src/
│   └── pinca_pecas/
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
    └── test_pdf_utils.py
```

## Requisitos

- Python **3.11+**.
- Windows 10/11 ou uma distribuição Linux desktop atual.

No Linux, o PySide6 normalmente já traz as bibliotecas Qt necessárias via wheel. Dependendo da distribuição e do ambiente gráfico, podem ser necessárias bibliotecas de sistema do X11/XCB disponibilizadas pelo próprio sistema operacional.

## Instalação recomendada

Crie um ambiente virtual na raiz do projeto.

### Windows — PowerShell

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e .
```

### Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e .
```

## Execução

Depois da instalação, o comando canônico é:

```bash
python -m pinca_pecas
```

A instalação também cria o comando:

```bash
pinca-pecas
```

Os launchers `run.bat` e `run.sh` também executam o pacote com `python -m pinca_pecas`. Eles configuram `src/` no `PYTHONPATH`, portanto são úteis inclusive durante desenvolvimento antes de uma instalação editável.

## Desenvolvimento

Instale as dependências de desenvolvimento:

```bash
python -m pip install -e ".[dev]"
```

Execute os testes:

```bash
python -m pytest
```

Também é possível iniciar diretamente do checkout:

```bash
python scripts/run_dev.py
```

## Dependências

As dependências são declaradas exclusivamente em `pyproject.toml`:

- `PySide6`
- `pypdf`
- `PyMuPDF`

Não é necessário manter `requirements.txt` duplicando essas informações.

## Build do executável

O executável deve ser gerado **no próprio sistema operacional de destino**. O PyInstaller não faz cross-compilation normal de Windows para Linux nem de Linux para Windows.

### Windows

```bat
build_windows.bat
```

Saída esperada:

```text
dist\Pinca_Pecas\Pinca_Pecas.exe
```

### Linux

```bash
./build_linux.sh
```

Saída esperada:

```text
dist/Pinca_Pecas/Pinca_Pecas
```

Os scripts instalam o extra `.[build]` e executam `scripts/build_executable.py`.

## Compatibilidade Windows/Linux

O código evita depender da sensibilidade a maiúsculas/minúsculas do filesystem. Assim, arquivos como `processo.pdf`, `PROCESSO.PDF` e `Processo.Pdf` são reconhecidos como PDFs tanto no Windows quanto no Linux.

Caminhos são tratados com `pathlib`, usando separadores nativos do sistema. Recursos da interface ficam dentro do pacote `pinca_pecas`, de forma que continuam disponíveis em instalação editável, wheel/site-packages e no bundle do PyInstaller.

## Recursos implementados

- Extração por marcadores/bookmarks.
- Filtros por título.
- Busca opcional sem diferenciar maiúsculas/minúsculas.
- Salvar/carregar filtros JSON.
- Marcar todos ou nenhum.
- Marcar peças a partir de texto encontrado no conteúdo do PDF.
- Preview de documento com zoom.
- Estimativa do tamanho da seleção.
- Exportação em arquivo único ou arquivos separados.
- Recriação de bookmarks úteis no PDF exportado.
- Extração de texto das páginas selecionadas.
- Processamento em lote de diretórios.
- Divisão de PDFs em blocos de páginas.
- Extração de atos recentes: Despacho, Decisão, Sentença, Ata de audiência, Acórdão e Voto.
- Operações demoradas executadas fora da thread da interface.
- Progresso e cancelamento cooperativo.
- Interface em PySide6.

## Nota sobre o programa original

O aplicativo original fornecido estava compilado com Nuitka e não continha o código-fonte Python. Esta versão reconstrói os fluxos observáveis e usa bibliotecas atuais (`PySide6`, `pypdf` e `PyMuPDF`). PDFs malformados ou estruturas de bookmarks não padronizadas podem apresentar diferenças de comportamento em relação ao executável antigo.
