"""Gera o launcher x64 com a aplicação Python incorporada como wheel."""
import shutil
import subprocess
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
with (root / "pyproject.toml").open("rb") as metadata:
    version = tomllib.load(metadata)["project"]["version"]

with TemporaryDirectory() as tmp:
    subprocess.run(["uv", "build", "--wheel", "--out-dir", tmp], cwd=root, check=True)
    wheel, = Path(tmp).glob("*.whl")
    subprocess.run([
        "dotnet", "build", str(root / "scripts/windows/Launcher.csproj"), "-c", "Release",
        "--artifacts-path", str(root / "build/launcher"), "-o", tmp,
        f"-p:Version={version}", f"-p:AppWheel={wheel}", f"-p:WheelName={wheel.name}",
    ], cwd=root, check=True)
    output = root / "dist" / "Pega_Pecas.exe"
    output.parent.mkdir(exist_ok=True)
    shutil.copy2(Path(tmp) / "Pega_Pecas.exe", output)
    print(output)
