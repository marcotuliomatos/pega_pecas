from __future__ import annotations

import os
import sys
from pathlib import Path


def asset_path(filename: str) -> Path:
    return Path(__file__).resolve().parent / "assets" / filename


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
    """Inclui o diretório informado pelo Qt carregado e os caminhos do usuário."""
    if not sys.platform.startswith("linux"):
        return

    try:
        from PySide6.QtCore import QCoreApplication, QLibraryInfo
    except ImportError:
        return

    paths: list[str] = []
    seen: set[str] = set()

    # Honra caminhos explicitamente fornecidos pelo ambiente do usuário.
    for value in os.environ.get("QT_PLUGIN_PATH", "").split(os.pathsep):
        if value and value not in seen:
            paths.append(value)
            seen.add(value)

    # QLibraryInfo vem do libQt6Core.so.6 do host, portanto este é o diretório
    # correto para aquela distribuição, sem listas de /usr/lib hard-coded.
    library_path_enum = getattr(QLibraryInfo, "LibraryPath", None)
    if library_path_enum is not None:
        plugins_key = library_path_enum.PluginsPath
    else:  # compatibilidade com bindings Qt6 mais antigos
        plugins_key = QLibraryInfo.PluginsPath

    system_plugins = QLibraryInfo.path(plugins_key)
    if system_plugins and system_plugins not in seen:
        paths.append(system_plugins)

    if paths:
        QCoreApplication.setLibraryPaths(paths)


def current_platform_name() -> str:
    if sys.platform.startswith("win"):
        return "Windows"
    if sys.platform.startswith("linux"):
        return "Linux"
    if sys.platform == "darwin":
        return "macOS"
    return sys.platform
