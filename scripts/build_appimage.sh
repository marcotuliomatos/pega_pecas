#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "Erro: o AppImage deve ser construído em Linux." >&2
    exit 1
fi

PYTHON="${PYTHON:-python3}"
APP_NAME="Pega_Pecas"
DESKTOP_ID="pega-pecas"
APPIMAGETOOL_VERSION="${APPIMAGETOOL_VERSION:-1.9.0}"

case "$(uname -m)" in
    x86_64|amd64)
        ARCH="x86_64"
        ;;
    aarch64|arm64)
        ARCH="aarch64"
        ;;
    *)
        echo "Erro: arquitetura não suportada: $(uname -m)." >&2
        echo "Este script suporta x86_64 e aarch64." >&2
        exit 1
        ;;
esac

VERSION="$($PYTHON - <<'PY'
from pathlib import Path
try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

with Path("pyproject.toml").open("rb") as fp:
    print(tomllib.load(fp)["project"]["version"])
PY
)"

BUILD_ROOT="${APPIMAGE_BUILD_DIR:-$ROOT_DIR/build/appimage}"
APPDIR="$BUILD_ROOT/${APP_NAME}.AppDir"
TOOLS_DIR="${APPIMAGE_TOOLS_DIR:-$ROOT_DIR/.cache/appimage-tools}"
OUTPUT_DIR="${APPIMAGE_OUTPUT_DIR:-$ROOT_DIR/dist}"
OUTPUT_FILE="$OUTPUT_DIR/Pega_Pecas-${VERSION}-${ARCH}.AppImage"
NUITKA_DIR="$ROOT_DIR/dist/$APP_NAME"
NUITKA_BIN="$NUITKA_DIR/$APP_NAME"
ICON_SOURCE="$ROOT_DIR/src/pega_pecas/assets/logo.png"

log() {
    printf '\n==> %s\n' "$*"
}

require_command() {
    if ! command -v "$1" >/dev/null 2>&1; then
        echo "Erro: comando obrigatório não encontrado: $1" >&2
        exit 1
    fi
}

require_command "$PYTHON"
require_command uname
require_command cp
require_command mkdir
require_command chmod
require_command rm
require_command ln
require_command mv
require_command find
require_command patchelf
require_command ldd

if [[ "${SKIP_NUITKA_BUILD:-0}" != "1" ]]; then
    log "Gerando bundle Linux standalone com Nuitka"
    "$PYTHON" "$ROOT_DIR/scripts/build_nuitka.py"
else
    log "Pulando Nuitka porque SKIP_NUITKA_BUILD=1"
fi

if [[ ! -x "$NUITKA_BIN" ]]; then
    echo "Erro: bundle standalone do Nuitka não encontrado em: $NUITKA_BIN" >&2
    echo "Execute scripts/build_linux.sh ou remova SKIP_NUITKA_BUILD=1." >&2
    exit 1
fi

if [[ ! -f "$ICON_SOURCE" ]]; then
    echo "Erro: ícone não encontrado em: $ICON_SOURCE" >&2
    exit 1
fi

log "Montando AppDir"
rm -rf "$APPDIR"
mkdir -p \
    "$APPDIR/usr/bin" \
    "$APPDIR/usr/lib/$DESKTOP_ID" \
    "$APPDIR/usr/share/applications" \
    "$APPDIR/usr/share/icons/hicolor/1024x1024/apps"

# Copiamos o standalone do Nuitka, mas o AppImage Linux usa deliberadamente
# o Qt6 do sistema. Isso mantém o Qt e os plugins de estilo na mesma pilha ABI
# do desktop (Breeze, Oxygen, Kvantum etc.) em vez de misturar Qt empacotado
# com plugins binários do host.
cp -a "$NUITKA_DIR/." "$APPDIR/usr/lib/$DESKTOP_ID/"
APP_LIB="$APPDIR/usr/lib/$DESKTOP_ID"

log "Removendo Qt6 empacotado pelo Nuitka"
rm -f "$APP_LIB"/libQt6*.so*
rm -rf "$APP_LIB/PySide6/qt-plugins"
# ICU entra no standalone apenas como dependência do Qt6 empacotado. Depois de
# remover esse Qt, deixá-lo no AppImage só aumenta tamanho e risco de conflito.
rm -f "$APP_LIB"/libicu*.so*

log "Isolando bibliotecas privadas do AppImage"
# Nuitka gera DT_RPATH. RPATH é herdado por dependências transitivas e faria
# bibliotecas privadas do bundle (por exemplo liblzma usada pelo Python)
# sombrearem dependências de plugins Qt/KDE do host. Regravar o mesmo caminho
# com patchelf converte-o em DT_RUNPATH, que vale apenas para dependências
# diretas e evita contaminar a pilha Qt do sistema.
while IFS= read -r -d '' elf_file; do
    if rpath="$(patchelf --print-rpath "$elf_file" 2>/dev/null)"; then
        if [[ -n "$rpath" ]]; then
            patchelf --set-rpath "$rpath" "$elf_file"
        fi
    fi
done < <(find "$APP_LIB" -type f -print0)

if find "$APP_LIB" -maxdepth 1 -type f -name 'libQt6*.so*' -print -quit | grep -q .; then
    echo "Erro: ainda existem bibliotecas Qt6 dentro do AppImage." >&2
    exit 1
fi
if [[ -d "$APP_LIB/PySide6/qt-plugins" ]]; then
    echo "Erro: ainda existem plugins Qt6 empacotados dentro do AppImage." >&2
    exit 1
fi

ln -sfn "../lib/$DESKTOP_ID/$APP_NAME" "$APPDIR/usr/bin/$APP_NAME"

cp "$ICON_SOURCE" "$APPDIR/$DESKTOP_ID.png"
cp "$ICON_SOURCE" "$APPDIR/usr/share/icons/hicolor/1024x1024/apps/$DESKTOP_ID.png"

cat > "$APPDIR/$DESKTOP_ID.desktop" <<EOF_DESKTOP
[Desktop Entry]
Type=Application
Name=Pega Peças
Comment=Extração, divisão e processamento de peças em PDFs
Exec=$APP_NAME
Icon=$DESKTOP_ID
Terminal=false
Categories=Office;Utility;
StartupNotify=true
X-AppImage-Version=$VERSION
X-AppImage-Arch=$ARCH
EOF_DESKTOP

cp "$APPDIR/$DESKTOP_ID.desktop" "$APPDIR/usr/share/applications/$DESKTOP_ID.desktop"

cat > "$APPDIR/AppRun" <<'EOF_APPRUN'
#!/usr/bin/env bash
set -e
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
APP_LIB="$HERE/usr/lib/pega-pecas"

# O AppImage contém a aplicação/Python, mas usa a pilha Qt6 do próprio sistema.
# O wheel do PySide6 registra um qt.conf interno apontando para a instalação Qt
# que veio dentro do próprio wheel. Como o AppImage remove deliberadamente essa
# cópia de Qt e seus plugins, esse qt.conf não pode continuar ativo: ele faria
# QLibraryInfo apontar para um diretório de plugins que não existe. Desativá-lo
# faz QLibraryInfo refletir os caminhos compilados no Qt6 realmente carregado do
# sistema; configure_native_qt_plugin_path() então restaura esses paths após o
# hook do Nuitka.
export PYSIDE_DISABLE_INTERNAL_QT_CONF=1
# Não definimos QT_PLUGIN_PATH: o Qt do host conhece seu diretório nativo de
# plugins e o aplicativo restaura esse caminho via QLibraryInfo antes de criar
# o QApplication. Variáveis de tema já existentes no desktop são preservadas.
export XDG_DATA_DIRS="$HERE/usr/share${XDG_DATA_DIRS:+:$XDG_DATA_DIRS}"

# Falha de forma explícita quando a distribuição não fornece o Qt6 necessário,
# em vez de produzir um erro obscuro do loader. O release Linux é construído
# contra Qt/PySide 6.2.4 para aceitar Qt6 6.2 ou posterior do host.
missing="$(
    for module in \
        "$APP_LIB/PySide6/QtCore.so" \
        "$APP_LIB/PySide6/QtGui.so" \
        "$APP_LIB/PySide6/QtWidgets.so"
    do
        ldd "$module" 2>/dev/null | awk '/=> not found/ { print $1 }'
    done | sort -u
)"

if [[ -n "$missing" ]]; then
    echo "Erro: faltam bibliotecas necessárias para executar o Pega Peças:" >&2
    echo "$missing" >&2
    echo >&2
    echo "Este AppImage usa o Qt 6 do sistema para respeitar o tema nativo." >&2
    echo "Instale Qt 6.2 ou posterior (Core, Gui e Widgets) pela sua distribuição." >&2
    exit 1
fi

exec "$HERE/usr/bin/Pega_Pecas" "$@"
EOF_APPRUN
chmod +x "$APPDIR/AppRun"

# Links na raiz são parte da convenção AppDir e ajudam ferramentas de integração.
ln -sfn "$DESKTOP_ID.png" "$APPDIR/.DirIcon"

if command -v desktop-file-validate >/dev/null 2>&1; then
    log "Validando arquivo .desktop"
    desktop-file-validate "$APPDIR/$DESKTOP_ID.desktop"
fi

if [[ -n "${APPIMAGETOOL:-}" ]]; then
    TOOL="$APPIMAGETOOL"
    if [[ ! -x "$TOOL" ]]; then
        echo "Erro: APPIMAGETOOL não aponta para um executável: $TOOL" >&2
        exit 1
    fi
elif command -v appimagetool >/dev/null 2>&1; then
    TOOL="$(command -v appimagetool)"
else
    mkdir -p "$TOOLS_DIR"
    TOOL="$TOOLS_DIR/appimagetool-${APPIMAGETOOL_VERSION}-${ARCH}.AppImage"
    TOOL_URL="${APPIMAGETOOL_URL:-https://github.com/AppImage/appimagetool/releases/download/${APPIMAGETOOL_VERSION}/appimagetool-${ARCH}.AppImage}"

    if [[ ! -x "$TOOL" ]]; then
        log "Baixando appimagetool ${APPIMAGETOOL_VERSION} para ${ARCH}"
        TMP_TOOL="$TOOL.part"
        rm -f "$TMP_TOOL"

        if command -v curl >/dev/null 2>&1; then
            curl -fL --retry 3 --connect-timeout 20 -o "$TMP_TOOL" "$TOOL_URL"
        elif command -v wget >/dev/null 2>&1; then
            wget -O "$TMP_TOOL" "$TOOL_URL"
        else
            echo "Erro: instale curl ou wget, ou defina APPIMAGETOOL=/caminho/appimagetool." >&2
            exit 1
        fi

        if [[ -n "${APPIMAGETOOL_SHA256:-}" ]]; then
            require_command sha256sum
            printf '%s  %s\n' "$APPIMAGETOOL_SHA256" "$TMP_TOOL" | sha256sum -c -
        fi

        mv "$TMP_TOOL" "$TOOL"
        chmod +x "$TOOL"
    fi
fi

mkdir -p "$OUTPUT_DIR"
rm -f "$OUTPUT_FILE"

APPIMAGETOOL_ARGS=()
if [[ -n "${APPIMAGE_RUNTIME_FILE:-}" ]]; then
    if [[ ! -f "$APPIMAGE_RUNTIME_FILE" ]]; then
        echo "Erro: APPIMAGE_RUNTIME_FILE não existe: $APPIMAGE_RUNTIME_FILE" >&2
        exit 1
    fi
    APPIMAGETOOL_ARGS+=(--runtime-file "$APPIMAGE_RUNTIME_FILE")
fi

log "Gerando AppImage ${ARCH}"
# --appimage-extract-and-run é interpretado pelo runtime quando TOOL é um
# AppImage e evita depender de FUSE (útil em containers e algumas distros).
if [[ "$TOOL" == *.AppImage ]]; then
    ARCH="$ARCH" VERSION="$VERSION" "$TOOL" --appimage-extract-and-run \
        "${APPIMAGETOOL_ARGS[@]}" "$APPDIR" "$OUTPUT_FILE"
else
    ARCH="$ARCH" VERSION="$VERSION" "$TOOL" \
        "${APPIMAGETOOL_ARGS[@]}" "$APPDIR" "$OUTPUT_FILE"
fi

chmod +x "$OUTPUT_FILE"

log "Build concluído"
echo "$OUTPUT_FILE"
echo
echo "Teste com:"
echo "  \"$OUTPUT_FILE\""
