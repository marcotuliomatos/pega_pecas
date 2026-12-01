"""Pega Peças — aplicação desktop para manipulação de peças em PDFs jurídicos."""

from importlib.metadata import version
from pathlib import Path

__all__ = ["__version__"]

# O checkout e o AppImage incluem os metadados da versão que está em uso.
_package = Path(__file__).resolve().parent
_project = _package / "pyproject.toml"
if not _project.is_file() and _package.parent.name == "src":
    _project = _package.parent.parent / "pyproject.toml"

if _project.is_file():
    try:
        import tomllib
    except ImportError:
        import tomli as tomllib
    with _project.open("rb") as stream:
        __version__ = tomllib.load(stream)["project"]["version"]
else:
    __version__ = version("pega-pecas")
