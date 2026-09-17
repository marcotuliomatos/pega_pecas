from __future__ import annotations

import importlib.util
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10 usado no build Linux de baseline Qt 6.2
    import tomli as tomllib


BUILD_IMPORTS = {
    "nuitka": "Nuitka",
    "PySide6": "PySide6",
    "pypdf": "pypdf",
    "fitz": "PyMuPDF",
}

APP_BASENAME = "Pega_Pecas"


def missing_build_dependencies() -> list[str]:
    return [
        package
        for module, package in BUILD_IMPORTS.items()
        if importlib.util.find_spec(module) is None
    ]


def build_venv_python(venv_dir: Path) -> Path:
    if sys.platform.startswith("win"):
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def venv_has_build_dependencies(python: Path) -> bool:
    probe = "import nuitka, PySide6, pypdf, fitz"
    return subprocess.call(
        [str(python), "-c", probe],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ) == 0


def bootstrap_build_environment(root: Path, missing: list[str]) -> int:
    """Cria/reutiliza um venv de build e reinicia este script dentro dele."""
    platform_name = "windows" if sys.platform.startswith("win") else "linux"
    default_venv = root / "build" / f"nuitka-{platform_name}-venv"
    venv_dir = Path(os.environ.get("PEGA_PECAS_BUILD_VENV", default_venv))
    venv_python = build_venv_python(venv_dir)

    if missing:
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

    if not venv_has_build_dependencies(venv_python):
        print("Instalando dependências do projeto e do Nuitka no venv...")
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
    env["PEGA_PECAS_BUILD_BOOTSTRAPPED"] = "1"
    return subprocess.call(
        [str(venv_python), str(Path(__file__).resolve())],
        cwd=root,
        env=env,
    )


def project_version(root: Path) -> str:
    with (root / "pyproject.toml").open("rb") as fp:
        return str(tomllib.load(fp)["project"]["version"])


def find_windows_clang_cl() -> Path | None:
    """Localiza o clang-cl x64 instalado pelo Visual Studio."""
    override = os.environ.get("PEGA_PECAS_CLANG_CL", "").strip()
    if override:
        candidate = Path(override)
        if candidate.is_file():
            return candidate
        print(
            f"Erro: PEGA_PECAS_CLANG_CL aponta para um arquivo inexistente: {candidate}",
            file=sys.stderr,
        )
        return None

    current = shutil.which("clang-cl")
    if current:
        return Path(current)

    candidates: list[Path] = []
    seen_roots: set[str] = set()
    for env_name in ("ProgramFiles", "ProgramFiles(x86)"):
        value = os.environ.get(env_name)
        if not value:
            continue
        vs_root = Path(value) / "Microsoft Visual Studio"
        key = str(vs_root).casefold()
        if key in seen_roots or not vs_root.is_dir():
            continue
        seen_roots.add(key)
        candidates.extend(
            vs_root.glob("*/*/VC/Tools/Llvm/x64/bin/clang-cl.exe")
        )

    if not candidates:
        return None

    # Visual Studio 18/17 etc.: preferimos a instalação de versão mais alta.
    return max(candidates, key=lambda path: str(path).casefold())


def configure_windows_clang(env: dict[str, str]) -> Path | None:
    clang_cl = find_windows_clang_cl()
    if clang_cl is None:
        print(
            "Erro: clang-cl x64 não encontrado. Instale 'C++ Clang tools for Windows' "
            "pelo Visual Studio Installer ou defina PEGA_PECAS_CLANG_CL.",
            file=sys.stderr,
        )
        return None

    clang_bin = str(clang_cl.parent)
    current_path = env.get("PATH", "")
    path_parts = [part for part in current_path.split(os.pathsep) if part]
    if clang_bin.casefold() not in {part.casefold() for part in path_parts}:
        env["PATH"] = clang_bin + (os.pathsep + current_path if current_path else "")

    print(f"Usando clang-cl: {clang_cl}")
    return clang_cl


def locate_standalone_dir(build_dir: Path, expected_executable: str) -> Path | None:
    candidates = sorted(path for path in build_dir.glob("*.dist") if path.is_dir())
    for candidate in candidates:
        if (candidate / expected_executable).is_file():
            return candidate

    if len(candidates) == 1:
        return candidates[0]
    return None


def normalize_executable_name(dist_dir: Path, expected_executable: str) -> bool:
    expected = dist_dir / expected_executable
    if expected.is_file():
        return True

    fallback_names = (
        "nuitka_entry.exe",
        "nuitka_entry",
        "nuitka_entry.bin",
        f"{APP_BASENAME}.bin",
    )
    for name in fallback_names:
        candidate = dist_dir / name
        if candidate.is_file():
            candidate.rename(expected)
            return True
    return False


def main() -> int:
    root = Path(__file__).resolve().parents[1]

    missing = missing_build_dependencies()
    if missing:
        if os.environ.get("PEGA_PECAS_BUILD_BOOTSTRAPPED") == "1":
            print(
                "Erro: ainda faltam dependências no ambiente de build: "
                + ", ".join(missing),
                file=sys.stderr,
            )
            return 1
        return bootstrap_build_environment(root, missing)

    src = root / "src"
    assets = src / "pega_pecas" / "assets"
    entrypoint = root / "scripts" / "nuitka_entry.py"
    version = project_version(root)
    is_windows = sys.platform.startswith("win")
    platform_name = "windows" if is_windows else "linux"
    expected_executable = f"{APP_BASENAME}.exe" if is_windows else APP_BASENAME

    build_dir = root / "build" / "nuitka" / platform_name
    final_dist = root / "dist" / APP_BASENAME
    shutil.rmtree(build_dir, ignore_errors=True)
    shutil.rmtree(final_dist, ignore_errors=True)
    build_dir.mkdir(parents=True, exist_ok=True)
    final_dist.parent.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable,
        "-m",
        "nuitka",
        "--mode=standalone",
        "--enable-plugin=pyside6",
        "--include-package-data=pega_pecas",
        f"--output-dir={build_dir}",
        f"--output-filename={expected_executable}",
        "--remove-output",
        "--assume-yes-for-downloads",
    ]

    if not is_windows:
        # No Linux, Clang consome substancialmente menos memória que GCC
        # neste bundle (PySide6 + PyMuPDF) e evita OOM durante o backend C.
        command.append("--clang")

    if is_windows:
        icon = assets / "logo.ico"
        command.extend(
            [
                # MSVC esgota o heap ao compilar a unidade C gigantesca gerada
                # para pymupdf.mupdf. clang-cl concluiu o mesmo build; mantemos
                # LTO desligado no Windows para reduzir pressão de memória.
                "--clang",
                "--lto=no",
                "--windows-console-mode=disable",
                "--company-name=Hudson Queiroz",
                "--product-name=Pega Peças",
                "--file-description=Pega Peças",
                f"--file-version={version}",
                f"--product-version={version}",
                "--copyright=Copyright Hudson Queiroz",
            ]
        )
        if icon.exists():
            command.append(f"--windows-icon-from-ico={icon}")

    extra_args = os.environ.get("PEGA_PECAS_NUITKA_ARGS", "").strip()
    if extra_args:
        command.extend(shlex.split(extra_args, posix=not is_windows))

    command.append(str(entrypoint))

    env = os.environ.copy()
    if is_windows and configure_windows_clang(env) is None:
        return 1

    existing_pythonpath = env.get("PYTHONPATH")
    env["PYTHONPATH"] = str(src) + (
        os.pathsep + existing_pythonpath if existing_pythonpath else ""
    )

    print(f"Gerando Pega Peças com Nuitka para {sys.platform}...")
    result = subprocess.call(command, cwd=root, env=env)
    if result != 0:
        return result

    standalone_dir = locate_standalone_dir(build_dir, expected_executable)
    if standalone_dir is None:
        print(
            f"Erro: diretório standalone do Nuitka não encontrado em {build_dir}.",
            file=sys.stderr,
        )
        return 1

    if not normalize_executable_name(standalone_dir, expected_executable):
        print(
            f"Erro: executável {expected_executable} não encontrado em {standalone_dir}.",
            file=sys.stderr,
        )
        return 1

    shutil.move(str(standalone_dir), str(final_dist))
    print(f"Build concluído em {final_dist / expected_executable}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
