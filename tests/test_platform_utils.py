from __future__ import annotations

import os
from pathlib import Path

import pinca_pecas.platform_utils as platform_utils


def test_native_qt_plugin_path_preserves_existing_and_adds_system(monkeypatch, tmp_path: Path):
    bundled = tmp_path / "bundled-plugins"
    system = Path("/usr/lib/qt6/plugins")

    monkeypatch.setattr(platform_utils.sys, "platform", "linux")
    monkeypatch.setenv("QT_PLUGIN_PATH", str(bundled))

    original_is_dir = Path.is_dir

    def fake_is_dir(path: Path) -> bool:
        if path == system:
            return True
        return original_is_dir(path)

    monkeypatch.setattr(Path, "is_dir", fake_is_dir)

    platform_utils.configure_native_qt_plugin_path()

    paths = os.environ["QT_PLUGIN_PATH"].split(os.pathsep)
    assert paths[0] == str(bundled)
    assert str(system) in paths


def test_native_qt_plugin_path_does_nothing_on_windows(monkeypatch):
    monkeypatch.setattr(platform_utils.sys, "platform", "win32")
    monkeypatch.setenv("QT_PLUGIN_PATH", "original")

    platform_utils.configure_native_qt_plugin_path()

    assert os.environ["QT_PLUGIN_PATH"] == "original"
