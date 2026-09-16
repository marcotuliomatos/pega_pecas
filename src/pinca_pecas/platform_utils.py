from __future__ import annotations

import os
import sys
from pathlib import Path


def asset_path(filename: str) -> Path:
    """Retorna um recurso do aplicativo em modo fonte ou empacotado pelo PyInstaller."""
    package_asset = Path(__file__).resolve().parent / "assets" / filename
    if package_asset.exists():
        return package_asset

    # PyInstaller one-file extrai os dados para _MEIPASS. Em one-dir esse caminho
    # também pode existir dependendo da versão/configuração do bootloader.
    bundle_root = getattr(sys, "_MEIPASS", None)
    if bundle_root:
        bundled_asset = Path(bundle_root) / "pinca_pecas" / "assets" / filename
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

    O runtime hook do PyInstaller para PySide6 define QT_PLUGIN_PATH para os
    plugins empacotados. Preservamos esse caminho (ele continua com prioridade)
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


def current_platform_name() -> str:
    if sys.platform.startswith("win"):
        return "Windows"
    if sys.platform.startswith("linux"):
        return "Linux"
    if sys.platform == "darwin":
        return "macOS"
    return sys.platform
