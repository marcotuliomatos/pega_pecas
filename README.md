# Pega Peças

O Pega Peças permite extrair peças de processos judiciais a partir dos marcadores de um PDF. Também divide documentos em blocos de páginas. Todo o processamento é feito no computador do usuário.

## Como usar

Na aba **Extração de Peças**, abra um PDF com marcadores. Cada marcador identifica uma peça e seu intervalo de páginas. Você pode filtrar a lista por título, localizar texto no documento e abrir uma prévia com um duplo clique. Marque as peças desejadas para salvá-las em um único PDF, em arquivos separados ou para extrair o texto.

Para processar uma pasta, faça a seleção em um PDF de referência. O programa procura nos demais arquivos os títulos dos marcadores que você marcou.

Na aba **Divisão por Páginas**, escolha quantas páginas cada parte deve ter. A divisão funciona com um PDF ou com uma pasta inteira, inclusive para documentos sem marcadores. A última parte conserva as páginas restantes.

## Windows e Linux

Os pacotes de distribuição dispensam a instalação manual do Python.

- **Windows x64** — Abra `Pega_Pecas.exe`. Na primeira execução, o aplicativo precisa de internet para baixar o WinPython e instalar as dependências. O ambiente fica em `%LOCALAPPDATA%\Pega Pecas` e é reutilizado nas próximas aberturas. O executável requer .NET Framework 4.8.
- **Linux x86_64** — Dê permissão de execução ao arquivo `.AppImage` e abra-o. O pacote usa o Qt 6 do sistema para respeitar o tema do desktop. A distribuição precisa fornecer bibliotecas Qt 6 compatíveis e o plugin de plataforma para Wayland ou X11.

## Desenvolvimento

O código-fonte requer Python 3.11 ou superior. Para executar a partir da raiz do repositório, use um ambiente virtual.

**Linux**

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m pega_pecas
```

**Windows (PowerShell)**

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m pega_pecas
```

## Geração dos pacotes

O workflow **Build e Release** gera o executável Windows e o AppImage. Para obter os dois arquivos sem publicar uma release, execute o workflow manualmente em uma branch. [Configuração do workflow](.github/workflows/release.yml)

Para gerar os pacotes localmente, execute `scripts/build_linux.sh` no Linux ou `scripts\build_windows.bat` no Windows. Ambos usam uv. O build do Windows também requer o SDK .NET 8 ou superior. Os arquivos gerados ficam em `dist/`.
