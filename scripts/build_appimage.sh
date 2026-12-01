#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

if [[ "$(uname -s)" != "Linux" ]]; then
    echo "Erro: o AppImage deve ser construído em Linux." >&2
    exit 1
fi

APP_NAME="Pega_Pecas"
DESKTOP_ID="pega-pecas"
APPIMAGETOOL_VERSION="${APPIMAGETOOL_VERSION:-1.9.0}"

ARCH="$(uname -m)"
if [[ "$ARCH" != x86_64 ]]; then
    echo "A baseline PySide6 deste AppImage requer Linux x86_64." >&2
    exit 1
fi
BUILD_ROOT="${APPIMAGE_BUILD_DIR:-$ROOT_DIR/build/appimage}"
TOOLS_DIR="${APPIMAGE_TOOLS_DIR:-$ROOT_DIR/.cache/appimage-tools}"
OUTPUT_DIR="${APPIMAGE_OUTPUT_DIR:-$ROOT_DIR/dist}"
mkdir -p "$BUILD_ROOT" "$OUTPUT_DIR"
APPDIR="$(mktemp -d "$BUILD_ROOT/AppDir.XXXXXXXX")"
trap 'rm -rf -- "$APPDIR"' EXIT
log() { printf '\n==> %s\n' "$*"; }
require_command() { command -v "$1" >/dev/null || { echo "Comando obrigatório: $1" >&2; exit 1; }; }

log "Preparando o Python redistribuível"
export UV_PYTHON_INSTALL_DIR="$BUILD_ROOT/interpretes"
uv python install 3.10
runtime_python="$(uv python find --managed-python --no-project 3.10)"
prefix="$("$runtime_python" -I -c 'import os, sys; print(os.path.realpath(sys.base_prefix))')"
mkdir -p "$APPDIR/usr"
cp -a "$prefix" "$APPDIR/usr/python"
python="$APPDIR/usr/python/bin/python3.10"
site="$("$python" -I -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
[[ "$(realpath "$site")" == "$(realpath "$APPDIR")/"* ]] || { echo "O Python não é relocável." >&2; exit 1; }
uv pip install --python "$python" --target "$site" -r "$SCRIPT_DIR/requirements-appimage.txt"
# O wheel inclui um runtime Qt completo. O AppImage utiliza o Qt do desktop.
# Omite a nota histórica PYSIDE-829 sobre código compilado na cópia distribuída.
sed -i '/^[[:space:]]*# PYSIDE-829:/d' "$site/PySide6/__init__.py"
rm -rf "$site/PySide6/Qt" "$site/PySide6/examples"
find "$site/PySide6" -maxdepth 1 -name 'Qt*.so' \
    ! -name 'QtCore.*' ! -name 'QtGui.*' ! -name 'QtWidgets.*' -delete
cp -a "$ROOT_DIR/src/pega_pecas" "$site/"
cp pyproject.toml "$site/pega_pecas/"
find "$site/pega_pecas" -type d -name __pycache__ -prune -exec rm -rf {} +
VERSION="$("$python" -I -c 'from pega_pecas import __version__; print(__version__)')"
OUTPUT_FILE="$OUTPUT_DIR/Pega_Pecas-${VERSION}-${ARCH}.AppImage"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" "$APPDIR/usr/share/icons/hicolor/1024x1024/apps"
cat > "$APPDIR/AppRun" <<'APPRUN'
#!/usr/bin/env bash
set -eu
root="$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")"
export PYSIDE_DISABLE_INTERNAL_QT_CONF=1
exec "$root/usr/python/bin/python3.10" -I -B -m pega_pecas "$@"
APPRUN
chmod 755 "$APPDIR" "$APPDIR/AppRun"
ln -s ../../AppRun "$APPDIR/usr/bin/$APP_NAME"
cp src/pega_pecas/assets/logo.png "$APPDIR/$DESKTOP_ID.png"
cp "$APPDIR/$DESKTOP_ID.png" "$APPDIR/usr/share/icons/hicolor/1024x1024/apps/$DESKTOP_ID.png"
ln -s "$DESKTOP_ID.png" "$APPDIR/.DirIcon"
cat > "$APPDIR/$DESKTOP_ID.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Pega Peças
Exec=$APP_NAME
Icon=$DESKTOP_ID
Terminal=false
Categories=Office;Utility;
X-AppImage-Version=$VERSION
EOF
cp "$APPDIR/$DESKTOP_ID.desktop" "$APPDIR/usr/share/applications/"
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
