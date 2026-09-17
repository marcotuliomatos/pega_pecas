from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QDialog, QFileDialog, QWidget


SETTINGS_ORGANIZATION = "Hudson Queiroz"
SETTINGS_APPLICATION = "Pega Peças"
_SETTINGS_PREFIX = "file_dialogs"


class RememberingFileDialogs:
    """QFileDialog com histórico de diretório independente por contexto.

    O diretório é persistido enquanto o usuário navega, inclusive quando o
    diálogo é cancelado. Cada ``key`` representa um histórico independente.
    """

    def __init__(self, settings: QSettings | None = None):
        self.settings = settings or QSettings(SETTINGS_ORGANIZATION, SETTINGS_APPLICATION)

    def last_directory(self, key: str) -> str:
        value = self.settings.value(f"{_SETTINGS_PREFIX}/{key}", "")
        directory = str(value or "")
        return directory if directory and Path(directory).is_dir() else ""

    def remember_directory(self, key: str, directory: str | Path) -> None:
        path = Path(directory).expanduser()
        if path.is_dir():
            self.settings.setValue(f"{_SETTINGS_PREFIX}/{key}", str(path.resolve()))

    def _prepare(self, dialog: QFileDialog, key: str) -> None:
        initial = self.last_directory(key)
        if initial:
            dialog.setDirectory(initial)
        dialog.directoryEntered.connect(lambda directory: self.remember_directory(key, directory))

    def _remember_dialog_directory(self, dialog: QFileDialog, key: str) -> None:
        directory = dialog.directory().absolutePath()
        if directory:
            self.remember_directory(key, directory)

    def open_file(
        self,
        parent: QWidget | None,
        title: str,
        key: str,
        name_filter: str,
    ) -> str:
        dialog = QFileDialog(parent, title)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
        dialog.setFileMode(QFileDialog.FileMode.ExistingFile)
        dialog.setNameFilter(name_filter)
        self._prepare(dialog, key)

        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        selected = dialog.selectedFiles() if accepted else []
        if selected:
            self.remember_directory(key, Path(selected[0]).parent)
        else:
            self._remember_dialog_directory(dialog, key)
        return selected[0] if selected else ""

    def save_file(
        self,
        parent: QWidget | None,
        title: str,
        key: str,
        name_filter: str,
        *,
        default_suffix: str = "",
    ) -> str:
        dialog = QFileDialog(parent, title)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptSave)
        dialog.setFileMode(QFileDialog.FileMode.AnyFile)
        dialog.setNameFilter(name_filter)
        if default_suffix:
            dialog.setDefaultSuffix(default_suffix.lstrip("."))
        self._prepare(dialog, key)

        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        selected = dialog.selectedFiles() if accepted else []
        if selected:
            self.remember_directory(key, Path(selected[0]).parent)
        else:
            self._remember_dialog_directory(dialog, key)
        return selected[0] if selected else ""

    def existing_directory(
        self,
        parent: QWidget | None,
        title: str,
        key: str,
    ) -> str:
        dialog = QFileDialog(parent, title)
        dialog.setAcceptMode(QFileDialog.AcceptMode.AcceptOpen)
        dialog.setFileMode(QFileDialog.FileMode.Directory)
        dialog.setOption(QFileDialog.Option.ShowDirsOnly, True)
        self._prepare(dialog, key)

        accepted = dialog.exec() == QDialog.DialogCode.Accepted
        selected = dialog.selectedFiles() if accepted else []
        if selected:
            self.remember_directory(key, selected[0])
        else:
            self._remember_dialog_directory(dialog, key)
        return selected[0] if selected else ""
