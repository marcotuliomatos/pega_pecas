from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QImage, QPixmap
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFileDialog,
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

from .platform_utils import asset_path


ASSET_DIR = asset_path("logo.png").parent


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Sobre o Pinça Peças")
        self.setModal(True)
        self.setFixedWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(10)

        logo = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        logo_path = ASSET_DIR / "logo.png"
        if logo_path.exists():
            pix = QPixmap(str(logo_path))
            logo.setPixmap(pix.scaled(170, 170, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        layout.addWidget(logo)

        title = QLabel("Pinça Peças")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        font = QFont("Helvetica", 19)
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        author = QLabel("Desenvolvido por Hudson Queiroz")
        author.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(author)

        free = QLabel("Uso gratuito.")
        free.setStyleSheet("color: #163f75;")
        free.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(free)

        no_sale = QLabel("Proibido a comercialização.")
        no_sale.setStyleSheet("color: #b42318;")
        no_sale.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(no_sale)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok)
        buttons.accepted.connect(self.accept)
        layout.addWidget(buttons)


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
        path, _ = QFileDialog.getSaveFileName(self, "Salvar como .txt", "", "Arquivos de Texto (*.txt)")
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
        controls.addStretch(1)
        root.addLayout(controls)

        self.status = QLabel("Carregando páginas...")
        root.addWidget(self.status)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.container = QWidget()
        self.pages_layout = QVBoxLayout(self.container)
        self.pages_layout.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter)
        self.scroll.setWidget(self.container)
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

    def render_pages(self):
        while self.pages_layout.count():
            item = self.pages_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        if fitz is None:
            self.status.setText("PyMuPDF não está instalado; a pré-visualização não está disponível.")
            return
        try:
            if self.doc is None:
                self.doc = fitz.open(self.pdf_path)
            for pos, page_index in enumerate(self.page_indices, 1):
                self.status.setText(f"Renderizando página {pos} de {len(self.page_indices)}...")
                page = self.doc.load_page(page_index)
                pix = page.get_pixmap(dpi=self.dpi, alpha=False)
                fmt = QImage.Format.Format_RGB888 if pix.n < 4 else QImage.Format.Format_RGBA8888
                image = QImage(pix.samples, pix.width, pix.height, pix.stride, fmt).copy()
                label = QLabel()
                label.setPixmap(QPixmap.fromImage(image))
                label.setStyleSheet("background: white; border: 1px solid #b8b8b8;")
                self.pages_layout.addWidget(label, alignment=Qt.AlignmentFlag.AlignHCenter)
            self.status.setText(f"Pronto. ({len(self.page_indices)} páginas exibidas)")
        except Exception as exc:
            self.status.setText(f"Erro ao carregar PDF: {exc}")

    def closeEvent(self, event):
        try:
            if self.doc is not None:
                self.doc.close()
        finally:
            event.accept()
