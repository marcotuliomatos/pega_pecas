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


def current_platform_name() -> str:
    if sys.platform.startswith("win"):
        return "Windows"
    if sys.platform.startswith("linux"):
        return "Linux"
    if sys.platform == "darwin":
        return "macOS"
    return sys.platform
