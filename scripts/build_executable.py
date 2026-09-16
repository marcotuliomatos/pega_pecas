from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path


BUILD_IMPORTS = {
    "PyInstaller": "PyInstaller",
    "PySide6": "PySide6",
    "pypdf": "pypdf",
    "fitz": "PyMuPDF",
}


def missing_build_dependencies() -> list[str]:
    """Retorna os pacotes necessários que não existem no Python atual."""
    return [
        package
        for module, package in BUILD_IMPORTS.items()
        if importlib.util.find_spec(module) is None
    ]


def build_venv_python(venv_dir: Path) -> Path:
    if sys.platform.startswith("win"):
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def bootstrap_build_environment(root: Path, missing: list[str]) -> int:
    """Cria um venv de build e reinicia este script dentro dele.

    Isso evita depender do Python global (inclusive Python da Microsoft Store,
    distribuições com PEP 668 etc.) e impede que o PyInstaller gere um bundle
    incompleto quando alguma dependência da aplicação não está instalada.
    """
    platform_name = "windows" if sys.platform.startswith("win") else "linux"
    default_venv = root / "build" / f"{platform_name}-venv"
    venv_dir = Path(os.environ.get("PINCA_PECAS_BUILD_VENV", default_venv))
    venv_python = build_venv_python(venv_dir)

    print(
        "Dependências de build ausentes no Python atual: "
        + ", ".join(missing)
    )

    if not venv_python.exists():
        print(f"Criando ambiente virtual de build em {venv_dir}...")
        result = subprocess.call(
            [sys.executable, "-m", "venv", str(venv_dir)],
            cwd=root,
        )
        if result != 0 or not venv_python.exists():
            print(
                "Erro: não foi possível criar o ambiente virtual de build.",
                file=sys.stderr,
            )
            return result or 1

    print("Instalando dependências do projeto e do PyInstaller no venv...")
    result = subprocess.call(
        [
            str(venv_python),
            "-m",
            "pip",
            "install",
            "-e",
            f"{root}[build]",
        ],
        cwd=root,
    )
    if result != 0:
        print(
            "Erro: falha ao instalar as dependências no ambiente de build.",
            file=sys.stderr,
        )
        return result

    env = os.environ.copy()
    env["PINCA_PECAS_BUILD_BOOTSTRAPPED"] = "1"
    return subprocess.call(
        [str(venv_python), str(Path(__file__).resolve())],
        cwd=root,
        env=env,
    )


def main() -> int:
    root = Path(__file__).resolve().parents[1]

    missing = missing_build_dependencies()
    if missing:
        if os.environ.get("PINCA_PECAS_BUILD_BOOTSTRAPPED") == "1":
            print(
                "Erro: ainda faltam dependências no ambiente de build: "
                + ", ".join(missing),
                file=sys.stderr,
            )
            return 1
        return bootstrap_build_environment(root, missing)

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
