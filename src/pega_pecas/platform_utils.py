from __future__ import annotations

import os
import sys
from pathlib import Path


def asset_path(filename: str) -> Path:
    """Retorna um recurso em modo fonte, instalado ou bundle standalone."""
    package_asset = Path(__file__).resolve().parent / "assets" / filename
    if package_asset.exists():
        return package_asset

    # Em builds standalone, os dados do pacote ficam ao lado do executável.
    executable_dir = Path(sys.executable).resolve().parent
    bundled_asset = executable_dir / "pega_pecas" / "assets" / filename
    if bundled_asset.exists():
        return bundled_asset

    return package_asset


def list_pdf_files(directory: str | os.PathLike[str]) -> list[Path]:
    """Lista PDFs sem depender da sensibilidade a caixa do sistema de arquivos."""
    root = Path(directory)
    if not root.is_dir():
        return []
    return sorted(
        (path for path in root.iterdir() if path.is_file() and path.suffix.casefold() == ".pdf"),
        key=lambda path: path.name.casefold(),
    )


def configure_native_qt_plugin_path() -> None:
    """Permite que o Qt6 use plugins/estilos nativos instalados no Linux.

    Preservamos qualquer caminho de plugins já configurado pelo bundle/ambiente
    e acrescentamos diretórios usuais do Qt6 do sistema, onde estilos como o
    Breeze são instalados.

    Em Windows/macOS nada é alterado: o Qt usa seus mecanismos nativos.
    """
    if not sys.platform.startswith("linux"):
        return

    paths = [
        value
        for value in os.environ.get("QT_PLUGIN_PATH", "").split(os.pathsep)
        if value
    ]

    system_candidates = (
        Path("/usr/lib/qt6/plugins"),
        Path("/usr/lib64/qt6/plugins"),
        Path("/usr/local/lib/qt6/plugins"),
        Path("/usr/local/lib64/qt6/plugins"),
        Path("/usr/lib/x86_64-linux-gnu/qt6/plugins"),
        Path("/usr/lib/aarch64-linux-gnu/qt6/plugins"),
        Path("/usr/lib/arm-linux-gnueabihf/qt6/plugins"),
    )

    seen = set(paths)
    for candidate in system_candidates:
        value = str(candidate)
        if candidate.is_dir() and value not in seen:
            paths.append(value)
            seen.add(value)

    if paths:
        os.environ["QT_PLUGIN_PATH"] = os.pathsep.join(paths)

    # O plugin PySide6 do Nuitka injeta código após o carregamento de QtCore
    # que chama QCoreApplication.setLibraryPaths() e restringe a busca aos
    # plugins empacotados. Portanto, no standalone, apenas definir
    # QT_PLUGIN_PATH antes do import não basta: precisamos reaplicar os paths
    # do host depois que QtCore (e o hook do Nuitka) terminou de inicializar,
    # mas ainda antes da criação do QApplication.
    try:
        from PySide6.QtCore import QCoreApplication
    except ImportError:
        return

    # Mantemos os caminhos do bundle primeiro. Isso evita que um plugin de
    # plataforma do host (por exemplo xcb) substitua o plugin compatível que
    # veio com o PySide6 empacotado. Os caminhos do sistema entram depois,
    # permitindo encontrar styles/platformthemes ausentes no bundle (Breeze,
    # integração KDE, qt6ct etc.).
    runtime_paths = [str(path) for path in QCoreApplication.libraryPaths() if path]
    seen_runtime = set(runtime_paths)
    for value in paths:
        if value not in seen_runtime:
            runtime_paths.append(value)
            seen_runtime.add(value)

    QCoreApplication.setLibraryPaths(runtime_paths)


def current_platform_name() -> str:
    if sys.platform.startswith("win"):
        return "Windows"
    if sys.platform.startswith("linux"):
        return "Linux"
    if sys.platform == "darwin":
        return "macOS"
    return sys.platform
