from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    src = root / "src"
    package = src / "pinca_pecas"
    assets = package / "assets"
    entrypoint = root / "scripts" / "pyinstaller_entry.py"

    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--windowed",
        "--name",
        "Pinca_Pecas",
        "--paths",
        str(src),
        "--add-data",
        f"{assets}{os.pathsep}pinca_pecas/assets",
    ]

    if sys.platform.startswith("win"):
        icon = assets / "logo.ico"
        if icon.exists():
            command.extend(["--icon", str(icon)])

    command.append(str(entrypoint))

    print(f"Gerando Pinça Peças para {sys.platform}...")
    return subprocess.call(command, cwd=root)


if __name__ == "__main__":
    raise SystemExit(main())
