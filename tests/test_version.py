from pathlib import Path
import tomllib

from pega_pecas import __version__


def test_package_and_project_versions_match():
    project_file = Path(__file__).resolve().parents[1] / "pyproject.toml"
    with project_file.open("rb") as handle:
        project = tomllib.load(handle)

    assert __version__ == "1.0"
    assert project["project"]["version"] == __version__
