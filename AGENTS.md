# AGENTS.md — Pega Peças

Instruções para agentes de programação (vibe coding, IDEs assistidas por IA e ferramentas de edição de código). Aplicam-se a todo o repositório. Leia este arquivo antes de alterar o projeto. As decisões explícitas do mantenedor prevalecem sobre sugestões genéricas de boas práticas.

## 1. Regras obrigatórias

- **Zero testes unitários.** Não crie `tests/`, testes de unidade, mocks, fixtures, infraestrutura de testes, dependências de `pytest`/`pytest-qt` ou etapas de execução desses testes no CI. Eles foram removidos por decisão expressa do mantenedor. Não os reintroduza sob outro nome. A validação deve ser prática, sobre o programa e os artefatos reais.
- **Aparência nativa do sistema.** Use Qt Widgets e o estilo escolhido pelo usuário no ambiente desktop. Não force Fusion, Breeze ou qualquer outro estilo; não implemente temas próprios, QSS, paletas, fontes ou cores artificiais para imitar o sistema. Não substitua controles nativos sem necessidade funcional.
- **Linux: um único AppImage executável, utilizando o Qt 6 e os plugins do sistema.** O requisito é respeitar qualquer tema Qt instalado, não apenas Breeze. Não empacote um tema específico como solução. Não volte a misturar um Qt privado com plugins binários do host.
- **Nuitka e Clang.** Use Nuitka em modo standalone, Clang no Linux e clang-cl no Windows com LTO desabilitado. PyInstaller foi descartado; não o reintroduza, nem como fallback.
- **Nada de caminhos de instalação do host hard-coded.** Descubra caminhos com APIs apropriadas, variáveis de ambiente, ferramentas do sistema e caminhos relativos ao projeto ou ao próprio pacote. Não suponha uma distribuição, usuário, letra de unidade, versão do Visual Studio ou localização do Qt. Um caminho interno controlado pelo projeto, relativo à raiz/AppDir, é diferente de um caminho absoluto do sistema.
- Preserve compatibilidade Windows/Linux, nomes, recursos existentes e comportamento da aplicação. Não faça refatorações extensas, alterações de UX, troca de dependências, renomeações ou mudanças de arquitetura não solicitadas.
- Todos os scripts `.sh` e `.bat` devem ficar em `scripts/`. A raiz do projeto é calculada a partir da localização dos scripts, não do diretório corrente do terminal.
- Não declare que uma correção funciona, que o build passou ou que a portabilidade foi comprovada sem evidência. Informe exatamente o que foi verificado e o que ainda não foi executado.

## 2. Identidade, propósito e origem

- Nome de apresentação: **Pega Peças**.
- Nome da distribuição Python e comando instalado: `pega-pecas`.
- Pacote Python: `pega_pecas`, sob `src/pega_pecas/`.
- Base dos nomes dos executáveis: `Pega_Pecas` (Windows: `Pega_Pecas.exe`).
- ID desktop: `pega-pecas`.
- Versão conhecida ao final do histórico de alterações: `1.0`. Na interface, `Pega Peças v1.0`, sem espaço entre `v` e o número. A versão futura deve ser obtida dos metadados, não fixada em vários pontos.
- Idioma da interface e comunicação com o mantenedor: português brasileiro. Preserve acentos, nomes e terminologia jurídica.
- Autor/organização já usados nos metadados e nas configurações Qt: `Hudson Queiroz`. Preserve esses identificadores; mudanças podem afetar as configurações persistentes do usuário.

O projeto é uma aplicação desktop para selecionar, extrair, visualizar e dividir peças de documentos PDF, especialmente PDFs com marcadores de processos judiciais. É uma reimplementação em Python/PySide6 do antigo **Pinça Peças v2.0**, cujo executável Windows compilado com Nuitka foi usado como referência. Não se dispõe do código-fonte original; não afirme que comportamentos inferidos são comprovadamente idênticos aos do original.

O processamento é local. Não introduza serviços externos, telemetria, envio de documentos, dependências de rede em tempo de execução ou OCR sem solicitação. PDFs judiciais e seus textos podem conter dados pessoais e sigilosos; não os exponha em logs, commits ou serviços externos.

## 3. Estrutura e responsabilidades

Estrutura esperada segundo os patches entregues até o `0016`. Confira o checkout real antes de editar: o repositório pode ter evoluído e o README pode ter conteúdo próprio do mantenedor.

```text
pega_pecas/
├── AGENTS.md
├── README.md
├── pyproject.toml
├── .gitignore
├── .github/
│   └── workflows/
│       └── release.yml
├── scripts/
│   ├── run.sh
│   ├── run.bat
│   ├── run_dev.py
│   ├── build_linux.sh
│   ├── build_windows.bat
│   ├── build_nuitka.py
│   ├── nuitka_entry.py
│   ├── build_appimage.sh
│   └── requirements-appimage.txt
└── src/
    └── pega_pecas/
        ├── __init__.py
        ├── __main__.py
        ├── app.py
        ├── main_window.py
        ├── dialogs.py
        ├── file_dialogs.py
        ├── models.py
        ├── pdf_utils.py
        ├── platform_utils.py
        ├── workers.py
        └── assets/
            ├── logo.png
            └── logo.ico
```

| Arquivo | Responsabilidade |
| --- | --- |
| `pyproject.toml` | Metadados, versão, dependências, layout `src`, entry point GUI e dados do pacote. Setuptools. |
| `__init__.py` / `__main__.py` | Versão Python (`__version__`) e execução por `python -m pega_pecas`. |
| `app.py` | Inicialização do Qt, configuração de plugins antes de `QApplication`, metadados da aplicação, janela e event loop. |
| `main_window.py` | Interface principal, abas, filtros, seleção, comandos, processamento em lote, integração com workers. |
| `dialogs.py` | Prévia PDF, zoom, progresso/cancelamento e visualização de texto. |
| `file_dialogs.py` | Diálogos de arquivos/pastas e históricos persistentes por contexto. |
| `models.py` | Modelo `Marker` e representação dos intervalos de páginas. |
| `pdf_utils.py` | Leitura de bookmarks, seleção/filtros, escrita e divisão de PDFs, busca e extração de texto, nomes de saída. |
| `platform_utils.py` | Particularidades do SO, recursos, descoberta de PDFs e configuração de caminhos de plugins Qt. |
| `workers.py` | `TaskWorker`, `QRunnable`, sinais Qt, progresso e cancelamento cooperativo. |
| `scripts/build_nuitka.py` | Orquestra build standalone, ambiente virtual, compilador, metadados e normalização da saída. |
| `scripts/build_appimage.sh` | Montagem do AppDir, retirada do Qt privado, AppRun, metadados desktop e geração do AppImage. |
| `.github/workflows/release.yml` | Builds nativos em runners Linux/Windows, artefatos e publicação por tag. |

Diretórios como `build/`, `dist/`, `.cache/`, `.venv/`, `__pycache__/`, `*.egg-info` e relatórios de crash são gerados, não constituem fonte de verdade. Não os versione. Não recrie diretório de testes.

## 4. Contratos funcionais

### Extração de Peças

A janela deve manter duas abas: **Extração de Peças** e **Divisão por Páginas**. A antiga aba de atos recentes foi removida deliberadamente. Não reintroduza essa aba nem o antigo diálogo de ajuda/sobre, a barra de status ou margens visuais arbitrárias sem pedido.

Fluxo de extração:

1. Abrir o PDF, ler seus marcadores (bookmarks/outline) e apresentar a lista de documentos com caixas de seleção.
2. Permitir seleção individual pelo clique na linha, bem como marcar/desmarcar todos. A árvore não deve exibir indicadores de expansão sem utilidade.
3. Sem filtros textuais e sem limitador, apresentar todos os marcadores. Nunca apresentar lista vazia apenas porque o usuário ainda não definiu filtros.
4. O limitador opcional **“Somente os [N] [primeiros/últimos] documentos”** é aplicado **antes** dos filtros textuais. Os termos textuais são alternativas (OU), pesquisados nos títulos, com opção de ignorar maiúsculas/minúsculas. Essa é a semântica implementada na reconstrução; não altere para E/AND por iniciativa própria.
5. Filtros determinam os documentos exibidos; as caixas efetivamente marcadas determinam quais peças serão processadas. Não confunda esses estados.
6. Oferecer prévia e zoom, exportação em um PDF único ou PDFs separados, extração de texto e busca por conteúdo.
7. Em “Marcar a partir do conteúdo”, a implementação entregue prioriza uma correspondência no título/marcador visível e recorre à pesquisa no texto do PDF quando necessário. Preserve o comportamento ou confirme a semântica desejada antes de mudar a busca.
8. No processamento de pasta em lote, usar os **títulos dos marcadores realmente selecionados no PDF de referência** como modelo para localizar as peças nos outros PDFs. Não usar indiscriminadamente todos os filtros ou todos os bookmarks do PDF de referência.

### Modelagem e integridade do PDF

- `Marker` é uma dataclass imutável com `title`, `start_page`, `end_page` e `depth`. Os índices são base zero, inclusive em ambas as extremidades. A interface exibe páginas numeradas a partir de 1.
- `load_markers` percorre o outline, mantém ordenação por página inicial, com ordenação estável para marcadores na mesma página, e determina o fim do intervalo pela próxima página inicial distinta ou pelo fim do documento.
- `unique_pages` deve produzir páginas válidas, ordenadas e sem duplicatas. Exportação não deve repetir uma página porque dois marcadores se sobrepõem.
- Ao extrair, preserve os bookmarks pertinentes com índices remapeados para o PDF resultante. Não prometa preservar integralmente a hierarquia ou toda a estrutura PDF sem verificar o código: a implementação de exportação recria os marcadores relevantes.
- Preserve metadados quando possível, integridade e ordem das páginas, nomes válidos no Windows e no Linux e extensão adequada. Não modifique o PDF de entrada silenciosamente.
- `pypdf` é usado para operações estruturais (outline, escrita/divisão e extração textual); PyMuPDF é usado na renderização da prévia. A antiga importação `fitz` é um alias de PyMuPDF, não um pacote adicional. Há aviso de depreciação de `fitz`; uma eventual migração para `import pymupdf` deve ajustar também as verificações de dependências do build. Não é a causa do erro de plugins Qt.
- Aceite extensões `.pdf` com variações de caixa. Não introduza OCR nem confunda PDF digitalizado sem texto com erro de leitura.
- Trate arquivos inválidos, marcadores problemáticos, páginas fora dos limites, entradas vazias e falhas de escrita de forma compreensível. Não silencie falhas importantes.

### Divisão por Páginas

Dividir em blocos consecutivos de N páginas, para um PDF ou uma pasta. A última parte pode ter menos páginas; não descarte o restante nem insira páginas em branco. O fluxo usa nomes como `<nome>_parte_1.pdf`. Preserve o layout horizontal do comando de divisão. Não altere a política de nomes/colisões sem necessidade ou solicitação.

### Configuração persistente

Os filtros salvos em JSON usam a estrutura abaixo e devem continuar aceitando o formato antigo (lista de strings).

```json
{
  "filters": ["Procuração", "Sentença"],
  "case_insensitive": true,
  "limit": {
    "enabled": true,
    "count": 5,
    "position": "últimos"
  }
}
```

Use UTF-8, preserve caracteres acentuados e valide dados carregados antes de atualizar a interface.

`RememberingFileDialogs`, em `file_dialogs.py`, usa `QSettings` (`file_dialogs/<contexto>`). O histórico é independente para cada tipo de diálogo e persiste entre execuções. Deve ser atualizado inclusive se o usuário navegar até outra pasta e cancelar o diálogo. Não substituir por um único “último diretório” global.

Chaves existentes: `extract/open_pdf`, `extract/save_pdf` (compartilhada entre saída única e separada), `extract/batch_input`, `extract/batch_output`, `extract/save_text`, `split/open_pdf`, `split/save_pdf`, `split/batch_input`, `split/batch_output`, `filters/save` e `filters/load`.

### Responsividade

Mantenha processamento demorado fora da thread da GUI quando aplicável. Preserve o contrato `progress(current, total, message)` e `cancelled()` dos workers. Use sinais Qt para comunicar resultado, erro e cancelamento. Não manipule widgets diretamente em threads de trabalho. Evite carregar PDFs grandes inteiros em memória sem necessidade.

## 5. Desenvolvimento local

Use ambiente virtual quando não estiver usando dependências fornecidas pelo sistema. Não instale pacotes no Python global à força nem contorne PEP 668 com `--break-system-packages`. Para o desenvolvimento normal, confira a versão Python e as dependências em `pyproject.toml`; o último estado conhecido declara Python >= 3.11, PySide6 >= 6.8 e < 7, pypdf >= 5 e < 7 e PyMuPDF >= 1.24 e < 2. Nuitka >= 4 e < 5 é extra de build, não requisito de uso do código-fonte.

Linux, a partir da raiz:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m pega_pecas
```

Windows, no PowerShell:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pega_pecas
```

Para usar o Qt do sistema também no desenvolvimento Linux, prefira as bindings PySide6 fornecidas e compatíveis com o Qt da distribuição quando disponíveis. Um wheel PySide6 em venv pode trazer seu próprio Qt; não confunda essa execução com a arquitetura do AppImage. Se usar venv com pacotes do sistema, confira qual binding/Qt está sendo importado e não reinstale um wheel incompatível por cima.

O comando instalado `pega-pecas`, `python scripts/run_dev.py` e os launchers em `scripts/` são outras entradas previstas. Confira os launchers reais; eles não devem resolver `src/` relativamente ao diretório `scripts/` por engano. Não há extra `[dev]` nem comando de testes a instalar/executar.

## 6. Empacotamento — regras e comandos

### Nuitka

O build é nativo em cada SO, com `--mode=standalone`, `--enable-plugin=pyside6` e inclusão dos dados do pacote `pega_pecas`. O entry point de build é `scripts/nuitka_entry.py`. O script Python centraliza a lógica; os `.sh` e `.bat` são launchers.

```bash
# Linux: bundle intermediário
scripts/build_linux.sh
# Linux: artefato de distribuição
scripts/build_appimage.sh
```

```bat
rem Windows, a partir da raiz do projeto
scripts\build_windows.bat
```

O build cria/reutiliza `build/nuitka-linux-venv` ou `build/nuitka-windows-venv` se faltarem dependências no Python atual. Preserva os metadados e o ícone do Windows. A distribuição intermediária fica em `dist/Pega_Pecas/`; no Windows é necessário entregar **a pasta inteira** em ZIP, não apenas o `.exe` isolado. Não há Python a instalar no computador Windows de destino. Não use onefile sem nova decisão do mantenedor.

Opções conhecidas:

| Variável | Finalidade |
| --- | --- |
| `PEGA_PECAS_NUITKA_ARGS` | Argumentos adicionais do Nuitka para diagnóstico ou ajustes. |
| `PEGA_PECAS_BUILD_VENV` | Ambiente virtual de build alternativo. |
| `PEGA_PECAS_CLANG_CL` | Caminho opcional fornecido pelo usuário para clang-cl no Windows. |
| `PYTHON` | Interpretador usado pelo script AppImage (padrão `python3`). |
| `SKIP_NUITKA_BUILD=1` | Reaproveitar bundle standalone existente; útil para alterações exclusivamente no AppRun/AppDir, desde que o bundle esteja atualizado. |
| `APPIMAGETOOL`, `APPIMAGETOOL_VERSION`, `APPIMAGE_RUNTIME_FILE` | Seleção do empacotador/runtime AppImage conforme suporte do script. |
| `APPIMAGE_BUILD_DIR`, `APPIMAGE_TOOLS_DIR`, `APPIMAGE_OUTPUT_DIR` | Diretórios alternativos para montagem, cache de ferramentas e saída. |

### Compiladores: escolhas já confirmadas

**Linux:** `--clang` por padrão. O GCC 16 apresentou esgotamento de memória no backend C do Nuitka 4.2.1 com Python 3.14 no Arch. `--low-memory --jobs=1 --lto=no` não resolveu. Apenas trocar para Clang 22.1.8 resolveu o build completo, inclusive com LTO automático. Não force low-memory, jobs=1 ou LTO desligado no Linux como tentativa genérica de corrigir memória.

**Windows:** `--clang --lto=no` por padrão (clang-cl). O MSVC 14.5 falhou com `C1002` e `LNK1257`, na unidade C muito grande `module.pymupdf.mupdf.c`; desligar LTO sozinho não resolveu. clang-cl com LTO desligado compilou com sucesso. O clang-cl instalado pelo Visual Studio pode não estar no `PATH` do terminal comum. `build_nuitka.py` procura o override, depois o `PATH`, depois as instalações do Visual Studio sob Program Files, buscando LLVM x64. Não fixe edição, versão ou diretório pessoal do Visual Studio; se melhorar a descoberta, use mecanismos próprios como `vswhere` quando disponíveis. Não selecione ARM64 para um build x64.

### AppImage Linux: Qt do host é requisito, não opção estética

Objetivo: distribuir **um arquivo executável** `dist/Pega_Pecas-<versão>-<arch>.AppImage`, sem instalador e sem exigir Python/PySide6 instalados no destino, utilizando o Qt 6 do sistema para que todos os estilos e integrações nativos funcionem. A saída publicada atualmente visa Linux x86_64/glibc. O script prevê aarch64, mas não há confirmação de release ARM. Um AppImage pode depender de bibliotecas do sistema; não confunda arquivo único com ausência absoluta de dependências.

Desenho decidido nos patches `0014` e `0016`:

1. Gerar o standalone Nuitka e copiá-lo para `AppDir/usr/lib/pega-pecas`.
2. Retirar `libQt6*.so*`, plugins Qt privados (`PySide6/qt-plugins`) e as cópias de ICU que o patch considerou provenientes do Qt empacotado. Manter as bindings PySide6/Shiboken e as dependências próprias necessárias ao programa. Se alterar essa etapa, analise o grafo de dependências antes de excluir bibliotecas.
3. Regravar RPATH dos ELF com `patchelf` para usar `DT_RUNPATH` em vez de `DT_RPATH`, evitando a herança transitiva de RPATH do bundle. Isso reduz a chance de interferência, mas **não garante isolamento completo** de bibliotecas com SONAME igual já carregadas no processo. Não trate RUNPATH como prova de compatibilidade.
4. O AppRun deve definir `PYSIDE_DISABLE_INTERNAL_QT_CONF=1` antes de iniciar o Python/Qt. O `qt.conf` interno do wheel PySide6 pode apontar para uma instalação que foi removida do AppImage.
5. O hook PySide6 do Nuitka pode redefinir `QCoreApplication.libraryPaths()` ao carregar QtCore. Depois desse carregamento e **antes** de criar `QApplication`, `configure_native_qt_plugin_path()` deve restaurar o diretório de plugins informado pelo `QLibraryInfo` do Qt carregado (`PluginsPath`) e respeitar os caminhos explicitamente definidos pelo usuário.
6. Não force `QT_STYLE_OVERRIDE`, `QT_QPA_PLATFORMTHEME`, `QT_QPA_PLATFORM` ou `LD_LIBRARY_PATH` globais. Preserve as preferências do ambiente, incluindo Wayland/X11 e configurações do desktop. Não acrescente listas fixas de diretórios de plugins de distribuições.
7. O AppRun verifica dependências Qt e deve apresentar erro claro se o runtime requerido estiver ausente/incompatível. O código atual usa `ldd` nos módulos PySide6; `ldd` sozinho não prova que um plugin carregará nem que os símbolos Qt privados são compatíveis. Verifique seus códigos de saída e a validade dos caminhos examinados ao mexer nessa lógica.

Não volte às estratégias abandonadas: empacotar só Breeze; forçar Fusion; compilar apenas no Arch para resolver a máquina do mantenedor; ou remover apenas `liblzma.so.5` como solução universal. Não coloque todos os diretórios de bibliotecas do host na frente do bundle de forma indiscriminada.

**Compatibilidade real e pendências:** a meta é ampla compatibilidade entre distribuições com Qt 6 compatível e seu tema instalado, não uma garantia de execução em todo Linux. PySide6/Shiboken, bibliotecas Qt privadas e QPA podem impor restrições além da compatibilidade pública de Qt 6. Não prometa que qualquer Qt >= 6.2 funcionará sem validação real. Se usar a pilha Qt do host se mostrar inviável com as bindings atuais, explique o problema e proponha alternativas antes de contrariar o requisito. Não reintroduza uma pilha Qt privada silenciosamente.

A configuração de CI entregue no `0014` escolheu Ubuntu 22.04, Python 3.10 e PySide6 6.2.4 em `scripts/requirements-appimage.txt` como baseline de build Linux, para tentar suportar Qt mais antigo. Existe uma **inconsistência a conferir** com os requisitos gerais de Python >= 3.11 e PySide6 >= 6.8 em `pyproject.toml`. O CI instala os requisitos Linux diretamente e o script acrescenta `src/` ao `PYTHONPATH`; isso pode evitar a instalação editável, mas não prova compatibilidade do código ou do Nuitka com a baseline. A resolução automática de dependências futuras e o fallback de venv também precisam ser considerados. Não altere essas versões sem verificar APIs usadas, requisitos declarados e artefato produzido. Builds locais podem usar versões diferentes, e por isso não equivalem à validação do CI.

## 7. GitHub Actions e releases

O workflow `.github/workflows/release.yml` chama-se **Build e Release**. Sua estrutura conhecida:

- `prepare`: lê a versão de `pyproject.toml`, valida a tag `v<versão>` e prepara release em rascunho quando aplicável. Não executa testes unitários.
- `linux`: build AppImage x86_64 em `ubuntu-22.04`, com Clang, patchelf e dependências de build/validação Qt. Publica artefato `.AppImage`.
- `windows`: build Windows x64 em `windows-2025`, Python 3.13, clang-cl e `--lto=no`. Chama diretamente `python scripts/build_nuitka.py` para não depender do `pause` do batch. Compacta o standalone em `Pega_Pecas-<versão>-Windows-x64.zip`.
- `publish`: publica o rascunho depois da conclusão bem-sucedida dos dois builds. As execuções manuais em branch devem produzir apenas artefatos; confira as condições de tag antes de usar `workflow_dispatch` sobre uma tag, pois as condições atuais baseiam-se na ref.

Artefatos de execução são retidos por 30 dias no workflow conhecido. O workflow também inclui verificações estruturais do AppImage (`ldd`, `readelf`, ausência de Qt interno). Isso não constitui teste unitário e não substitui executar a GUI. Não invente novas barreiras artificiais de CI. Confira as versões das actions e disponibilidade das imagens de runner antes de alterá-las; não assuma que são eternamente válidas. Se atualizar dependências ou runners, preserve o contrato de compatibilidade do artefato.

Para testar um build sem publicar release: enviar as alterações para uma branch e abrir **Actions → Build e Release → Run workflow**, selecionando a branch correta. Para uma release real, a versão em `pyproject.toml`, `__version__`, janela, metadados do Windows e nome do artefato deve ser consistente. A tag é `v` seguido da versão, por exemplo:

```bash
git tag -a v1.0 -m "Pega Peças v1.0"
git push origin v1.0
```

Exemplo apenas para uma tag ainda inexistente, com a versão correspondente e autorização explícita para publicar. Não recrie tags publicadas nem faça push/force-push/release automaticamente. Não altere versões por conta própria. Se uma release já existir e o workflow usar `--clobber`, tenha cuidado: a substituição de assets de uma release publicada não equivale a publicar atomicamente um novo rascunho.

## 8. Diagnóstico e validação prática (sem testes unitários)

O que interessa é a execução verdadeira, não mocks que simulam diretórios ou chamam funções isoladas. Faça verificações proporcionais à alteração: executar o programa, conferir comportamento com documentos reais/autorizados, inspecionar o artefato efetivamente produzido e diagnosticar dependências reais. Não acrescente uma suíte automatizada de testes.

### Caso histórico: tema Qt não carregado

O AppImage antigo, construído no Ubuntu 22.04 e executado no Arch/KDE, encontrava `KDEPlasmaPlatformTheme6.so`, `breeze6.so` e `oxygen6.so`, mas não conseguia carregá-los:

```text
liblzma.so.5: version `XZ_5.4' not found
(required by /usr/lib/libKF6Archive.so.6)
```

A `liblzma` antiga do bundle sombreava a do host. Não era ausência de Breeze nem um problema de nome do tema. Esse log motivou a decisão de não misturar duas pilhas Qt. O caminho `/usr/lib` aparece aqui como evidência histórica, não como caminho a ser usado no código.

Depois do `0014`, um AppImage compilado localmente falhou na inicialização:

```text
Could not find the Qt platform plugin "wayland" in ""
Could not find the Qt platform plugin "xcb" in ""
```

O `0016` introduziu `PYSIDE_DISABLE_INTERNAL_QT_CONF=1` como correção para a hipótese do `qt.conf` interno do PySide6. **Não há confirmação de execução bem-sucedida após o 0016 no histórico disponível.** Investigue a partir do estado atual se esse problema persistir. Não considere o empacotamento Linux concluído só porque a compilação ou o workflow terminou.

Comandos de diagnóstico (execute na raiz ou ajuste apenas o caminho do artefato):

```bash
QT_DEBUG_PLUGINS=1 ./dist/Pega_Pecas-1.0-x86_64.AppImage 2>&1 | tee /tmp/pega-qt-plugins.log
```

Observe os caminhos pesquisados, `loaded library`, `cannot load`, `undefined symbol` e versões de símbolos ausentes. Inspecione o AppDir extraído quando necessário (`--appimage-extract`, preferencialmente em diretório temporário); confira as bibliotecas e caminhos com `readelf -d`, `ldd` e as ferramentas do loader. Para diagnosticar temporariamente o 0016 sem reconstruir, pode-se iniciar com `PYSIDE_DISABLE_INTERNAL_QT_CONF=1` no ambiente. Se apenas o AppRun mudar, `SKIP_NUITKA_BUILD=1` pode economizar recompilação.

Critérios práticos de aceitação, quando pertinentes à alteração:

- O AppImage real abre a janela no Linux com o Qt e o tema selecionado pelo usuário, sem ajustes manuais de paths, sem fallback indevido para Fusion e sem falhas Wayland/X11. Confira o carregamento do plugin realmente selecionado; não fixe Breeze como condição para usuários que escolheram outro tema. Para alegar compatibilidade entre distribuições, experimente de fato mais de um ambiente compatível.
- O ZIP Windows extraído abre em máquina de destino sem Python instalado, com ícone, versão e estilo nativo. O build concluído não prova por si só o funcionamento do portátil.
- Em operações PDF afetadas, confira visualmente os marcadores, intervalos, filtros, seleção, arquivos resultantes e conteúdo/paginação. Verifique que os originais ficaram intactos.
- Em mudanças de interface, confira interação real, progresso e cancelamento, e persistência de diretórios ao fechar/reabrir o programa.
- Em mudanças de empacotamento, confira dependências reais, conteúdo do pacote e retorno dos comandos de build. Não ignore logs de erro nem mascare falhas para fazer o CI passar.

Não use documentos privados do mantenedor em validações sem permissão. Não fabrique resultados de execução. Avise quando uma verificação depender de um desktop/OS ao qual você não tem acesso.

## 9. Fluxo de trabalho com agentes e Git

1. Leia `AGENTS.md`, `git status`, os arquivos relevantes, o diff local e o histórico pertinente. O checkout atual é fonte de verdade para editar; este documento registra decisões e o estado histórico conhecido, não substitui a inspeção do código.
2. Faça a menor alteração que resolva a causa. Preserve código e modificações locais do mantenedor. Não altere o README em patches funcionais comuns: ele já divergiu das versões geradas e causou conflitos repetidos. Se a tarefa for documentação, edite apenas o conteúdo solicitado, a partir do arquivo atual.
3. Em bugs, procure evidência reproduzível (log, erro do compilador, saída de loader, comportamento real). Diferencie hipótese de causa confirmada. Evite séries de patches especulativos para o mesmo erro. Consulte documentação upstream quando a compatibilidade de ferramentas/dependências for decisiva.
4. Não acrescente testes unitários. Não execute `pytest`. Verifique a sintaxe dos arquivos alterados e a coerência do diff; quando viável, execute o build ou o fluxo real afetado. Informe os limites da verificação.
5. Em um agente com acesso direto ao repositório, edite os arquivos solicitados e apresente um resumo do diff. Toda alteração relevante no código deve ser registrada em um commit local no Git após a validação, incluindo apenas os arquivos pertinentes à tarefa. Push e publicação de release exigem autorização explícita do mantenedor. Em atendimento por chat, entregue **patch Git incremental `.patch`**, não ZIP completo do projeto. Valide o patch com `git apply --check` no estado correto quando disponível. Não use `git apply --reject` para contornar conflitos nem substitua arquivos inteiros apenas para evitar contexto sem justificar.
6. Quando entregar um patch, forneça separadamente os comandos de conferência e aplicação a partir da raiz, e depois o comando de commit (condicionado à aplicação correta). Evite `git add -A` se houver alterações não relacionadas. O mantenedor costuma salvar patches em `~/Downloads`.

Exemplo de entrega:

```bash
git apply --check ~/Downloads/NNNN-descricao.patch
git apply ~/Downloads/NNNN-descricao.patch
```

Commit separado:

```bash
git add <arquivos-alterados>
git commit -m "fix: descricao objetiva"
```

Prefira mensagens de commit concisas, em português, com prefixos convencionais (`fix:`, `feat:`, `build:`, `ci:`, `docs:`, `refactor:`). Não apague trabalho local, reescreva histórico, publique segredos ou faça alterações destrutivas sem autorização. Não trate um patch produzido contra uma reconstrução antiga como validado contra o checkout real.

## 10. Histórico resumido e decisões que não devem ser revertidas

| Patches | Alteração consolidada ou decisão |
| --- | --- |
| `0001`–`0004-v2` | Marcadores sem filtro, seleção em lote pelos títulos marcados, aparência Qt nativa, limitador primeiros/últimos antes de filtros OU, duas abas e ajustes de interface. |
| `0002` | Isolamento de dependências de build por PEP 668; não instalar no Python global à força. |
| `0005` | Correção histórica de build Windows ainda com PyInstaller; superada pela migração. |
| `0006-v2`–`0007` | Rename para Pega Peças, versão 1.0 e históricos independentes de diálogos com QSettings. |
| `0008-v2`–`0009` | Migração para Nuitka, remoção do PyInstaller, scripts em `scripts/` e tratamento de metadados de build antigos. O migrador temporário não deve voltar a ser necessário. |
| `0010-v2` | Clang padrão no Linux. O `0010` de low-memory foi descartado. |
| `0011` | Correção histórica dos caminhos Qt do host depois do hook do Nuitka; a estratégia de coexistência com Qt privado foi superada pelo `0014`. |
| `0012` | clang-cl automático no Windows e LTO desligado. |
| `0013` | GitHub Actions para builds paralelos e release por tag. |
| `0014` | AppImage sem Qt privado, paths consultados no Qt do host e baseline Linux específica no CI. A compatibilidade precisa de confirmação. |
| `0015-v2` | Remoção total de testes unitários e de pytest, inclusive do CI. Substitui o `0015` anterior. |
| `0016` | Desativação do `qt.conf` interno do PySide6 no AppRun; resultado final em execução ainda não registrado. |

Esses números referem-se a patches entregues durante a evolução do projeto, não necessariamente a arquivos presentes no Git. Não reaplique patches antigos automaticamente. Confira o histórico e o checkout antes de qualquer mudança.

Em caso de dúvida entre uma solução genérica de IA e uma decisão explícita deste projeto, preserve a decisão do mantenedor e explique os trade-offs reais. O objetivo é um programa simples, funcional, nativo e distribuível, com manutenção direta e sem infraestrutura desnecessária.
