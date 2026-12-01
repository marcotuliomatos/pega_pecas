from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

try:
    import fitz
except Exception:  # pragma: no cover - ambiente sem PyMuPDF
    fitz = None

from .file_dialogs import RememberingFileDialogs
from .platform_utils import asset_path


ASSET_DIR = asset_path("logo.png").parent


class ProgressDialog(QDialog):
    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self.setMinimumWidth(440)
        self._cancel_callback = None

        layout = QVBoxLayout(self)
        self.status = QLabel("Iniciando...")
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        layout.addWidget(self.bar)
        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.clicked.connect(self._cancel)
        layout.addWidget(self.cancel_button, alignment=Qt.AlignmentFlag.AlignRight)

    def set_cancel_callback(self, callback):
        self._cancel_callback = callback

    def update_progress(self, current: int, total: int, text: str = ""):
        if total > 0:
            self.bar.setRange(0, total)
            self.bar.setValue(min(current, total))
        else:
            self.bar.setRange(0, 0)
        if text:
            self.status.setText(text)

    def _cancel(self):
        self.cancel_button.setEnabled(False)
        self.status.setText("Cancelando...")
        if self._cancel_callback:
            self._cancel_callback()

    def reject(self):
        self._cancel()


class TextViewerDialog(QDialog):
    def __init__(self, text_content: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Texto Extraído")
        self.file_dialogs = RememberingFileDialogs()
        self.resize(800, 600)
        layout = QVBoxLayout(self)
        self.editor = QPlainTextEdit()
        self.editor.setPlainText(text_content)
        layout.addWidget(self.editor)
        buttons = QHBoxLayout()
        save = QPushButton("Salvar como .txt")
        close = QPushButton("Fechar")
        save.clicked.connect(self.save_text)
        close.clicked.connect(self.accept)
        buttons.addStretch(1)
        buttons.addWidget(save)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    def save_text(self):
        path = self.file_dialogs.save_file(
            self,
            "Salvar como .txt",
            "extract/save_text",
            "Arquivos de Texto (*.txt)",
            default_suffix="txt",
        )
        if not path:
            return
        if not path.lower().endswith(".txt"):
            path += ".txt"
        try:
            Path(path).write_text(self.editor.toPlainText(), encoding="utf-8")
            QMessageBox.information(self, "Sucesso", f"Arquivo salvo em:\n{path}")
        except Exception as exc:
            QMessageBox.critical(self, "Erro ao Salvar", f"Não foi possível salvar o arquivo.\nErro: {exc}")


class PreviewDialog(QDialog):
    def __init__(self, pdf_path: str, page_indices: list[int], title: str, parent=None):
        super().__init__(parent)
        self.pdf_path = pdf_path
        self.page_indices = page_indices
        self.dpi = 110
        self.doc = None
        self.page_position = 0
        self.setWindowTitle(f"Pré-visualização: {title}")
        self.resize(900, 720)

        root = QVBoxLayout(self)
        controls = QHBoxLayout()
        self.zoom_out = QPushButton("−")
        self.zoom_in = QPushButton("+")
        self.zoom_label = QLabel(self._zoom_text())
        self.zoom_label.setMinimumWidth(70)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        controls.addWidget(self.zoom_out)
        controls.addWidget(self.zoom_label)
        controls.addWidget(self.zoom_in)
        self.previous = QPushButton("Página anterior")
        self.following = QPushButton("Próxima página")
        self.previous.clicked.connect(lambda: self.move_page(-1))
        self.following.clicked.connect(lambda: self.move_page(1))
        controls.addWidget(self.previous)
        controls.addWidget(self.following)
        controls.addStretch(1)
        root.addLayout(controls)

        self.status = QLabel("Carregando páginas...")
        root.addWidget(self.status)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.page_image = QLabel()
        self.page_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.scroll.setWidget(self.page_image)
        root.addWidget(self.scroll, 1)

        self.zoom_out.clicked.connect(lambda: self.change_zoom(-20))
        self.zoom_in.clicked.connect(lambda: self.change_zoom(20))
        QTimer.singleShot(0, self.render_pages)

    def _zoom_text(self) -> str:
        return f"{round(self.dpi / 72 * 100)}%"

    def change_zoom(self, delta: int):
        self.dpi = max(50, min(300, self.dpi + delta))
        self.zoom_label.setText(self._zoom_text())
        self.render_pages()

    def move_page(self, delta: int):
        self.page_position += delta
        self.render_pages()
        self.scroll.verticalScrollBar().setValue(0)

    def render_pages(self):
        self.previous.setEnabled(self.page_position > 0)
        self.following.setEnabled(self.page_position + 1 < len(self.page_indices))
        self.page_image.clear()
        if fitz is None:
            self.status.setText("PyMuPDF não está instalado; a pré-visualização não está disponível.")
            return
        try:
            if self.doc is None:
                self.doc = fitz.open(self.pdf_path)
            page = self.doc.load_page(self.page_indices[self.page_position])
            pix = page.get_pixmap(dpi=self.dpi, alpha=False)
            image = QImage(pix.samples, pix.width, pix.height, pix.stride, QImage.Format.Format_RGB888)
            self.page_image.setPixmap(QPixmap.fromImage(image))
            self.status.setText(f"Página {self.page_position + 1} de {len(self.page_indices)}")
        except Exception as exc:
            self.status.setText(f"Erro ao carregar PDF: {exc}")

    def closeEvent(self, event):
        try:
            if self.doc is not None:
                self.doc.close()
        finally:
            event.accept()
