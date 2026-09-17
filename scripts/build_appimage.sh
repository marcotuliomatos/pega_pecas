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
import tomllib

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

# Mantém a distribuição standalone do Nuitka intacta. Bibliotecas e extensões
# nativas permanecem ao lado do executável, exatamente como o Nuitka gerou.
cp -a "$NUITKA_DIR/." "$APPDIR/usr/lib/$DESKTOP_ID/"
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

# Preserva o ambiente do desktop e torna os plugins Qt6 do host visíveis.
# O bundle standalone continua contendo seus próprios plugins essenciais; estes
# diretórios adicionais permitem carregar estilos do sistema, como Breeze.
export XDG_DATA_DIRS="$HERE/usr/share${XDG_DATA_DIRS:+:$XDG_DATA_DIRS}"

qt_system_plugins=()
for candidate in \
    /usr/lib/qt6/plugins \
    /usr/lib64/qt6/plugins \
    /usr/local/lib/qt6/plugins \
    /usr/local/lib64/qt6/plugins \
    /usr/lib/x86_64-linux-gnu/qt6/plugins \
    /usr/lib/aarch64-linux-gnu/qt6/plugins \
    /usr/lib/arm-linux-gnueabihf/qt6/plugins
do
    if [[ -d "$candidate" ]]; then
        qt_system_plugins+=("$candidate")
    fi
done

if (( ${#qt_system_plugins[@]} )); then
    system_qt_plugin_path="$(IFS=:; echo "${qt_system_plugins[*]}")"
    if [[ -n "${QT_PLUGIN_PATH:-}" ]]; then
        export QT_PLUGIN_PATH="$QT_PLUGIN_PATH:$system_qt_plugin_path"
    else
        export QT_PLUGIN_PATH="$system_qt_plugin_path"
    fi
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
