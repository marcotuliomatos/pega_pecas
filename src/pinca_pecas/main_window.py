from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QAction, QCloseEvent, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QRadioButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .dialogs import ASSET_DIR, AboutDialog, PreviewDialog, ProgressDialog, TextViewerDialog
from .models import Marker
from .platform_utils import list_pdf_files
from .pdf_utils import (
    extract_recent_acts,
    extract_text_from_pages,
    filter_markers,
    find_text_page,
    format_size,
    load_markers,
    markers_by_titles,
    sanitize_filename,
    save_pages_as_pdf,
    split_pdf,
    unique_pages,
)
from .workers import TaskWorker


MARKER_ROLE = Qt.ItemDataRole.UserRole


class MarkerTree(QTreeWidget):
    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Space, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            selected = self.selectedItems()
            if selected:
                target = Qt.CheckState.Unchecked if any(i.checkState(0) == Qt.CheckState.Checked for i in selected) else Qt.CheckState.Checked
                for item in selected:
                    item.setCheckState(0, target)
                return
        super().keyPressEvent(event)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pinça Peças v 2.0")
        self.resize(980, 820)
        self.setMinimumSize(850, 700)
        icon_path = ASSET_DIR / "logo.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.thread_pool = QThreadPool.globalInstance()
        self.active_worker: TaskWorker | None = None
        self.progress_dialog: ProgressDialog | None = None

        self.current_pdf_path: str | None = None
        self.total_pdf_size = 0
        self.total_pages = 0
        self.all_markers: list[Marker] = []
        self.active_filters: list[str] = []

        self.split_pdf_path: str | None = None
        self.split_total_pages = 0
        self.acts_pdf_path: str | None = None
        self.acts_total_pages = 0

        self._build_menu()
        self._build_ui()
        self.statusBar().showMessage("Pronto")

    # ---------- estrutura visual ----------
    def _build_menu(self):
        menu = self.menuBar().addMenu("Ajuda")
        about = QAction("Sobre o Pinça Peças", self)
        about.triggered.connect(self.show_about)
        menu.addAction(about)

    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(12, 12, 12, 12)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.tab_extract = QWidget()
        self.tab_split = QWidget()
        self.tab_acts = QWidget()
        self.tabs.addTab(self.tab_extract, "Extração por Peças")
        self.tabs.addTab(self.tab_split, "Divisão por Páginas")
        self.tabs.addTab(self.tab_acts, "Extração por Atos Recentes")
        self._build_extract_tab()
        self._build_split_tab()
        self._build_acts_tab()

    def _build_extract_tab(self):
        root = QVBoxLayout(self.tab_extract)

        open_group = QGroupBox("1. Abrir Arquivo (para extração)")
        open_layout = QHBoxLayout(open_group)
        open_btn = QPushButton("Abrir PDF")
        open_btn.clicked.connect(self.open_pdf_for_extraction)
        self.pdf_label = QLabel("Nenhum arquivo selecionado.")
        self.pdf_label.setStyleSheet("color: #b42318;")
        self.pdf_label.setWordWrap(True)
        self.view_all_btn = QPushButton("Ver Todos os Marcadores")
        self.view_all_btn.setEnabled(False)
        self.view_all_btn.clicked.connect(self.view_all_markers)
        open_layout.addWidget(open_btn)
        open_layout.addWidget(self.pdf_label, 1)
        open_layout.addWidget(self.view_all_btn)
        root.addWidget(open_group)

        filter_group = QGroupBox("2. Filtros")
        fl = QVBoxLayout(filter_group)
        line = QHBoxLayout()
        self.filter_entry = QLineEdit()
        self.filter_entry.setPlaceholderText("Digite um filtro e pressione Enter")
        self.filter_entry.returnPressed.connect(self.add_filter)
        add_btn = QPushButton("Adicionar")
        add_btn.clicked.connect(self.add_filter)
        self.case_insensitive = QCheckBox("Ignorar maiúsculas/minúsculas")
        self.case_insensitive.toggled.connect(self.refresh_extract_results)
        line.addWidget(self.filter_entry, 1)
        line.addWidget(add_btn)
        line.addWidget(self.case_insensitive)
        fl.addLayout(line)

        badge_scroll = QScrollArea()
        badge_scroll.setWidgetResizable(True)
        badge_scroll.setFixedHeight(58)
        badge_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.badge_container = QWidget()
        self.badge_layout = QHBoxLayout(self.badge_container)
        self.badge_layout.setContentsMargins(0, 4, 0, 4)
        self.badge_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        badge_scroll.setWidget(self.badge_container)
        fl.addWidget(badge_scroll)

        filter_buttons = QHBoxLayout()
        save_filters = QPushButton("Salvar Filtros")
        load_filters = QPushButton("Carregar Filtros")
        save_filters.clicked.connect(self.save_filters)
        load_filters.clicked.connect(self.load_filters)
        filter_buttons.addWidget(save_filters)
        filter_buttons.addWidget(load_filters)
        filter_buttons.addStretch(1)
        fl.addLayout(filter_buttons)
        root.addWidget(filter_group)

        results_group = QGroupBox("3. Documentos Encontrados (Espaço/Enter para marcar, Duplo-clique para preview)")
        results_layout = QVBoxLayout(results_group)
        controls = QHBoxLayout()
        check_all = QPushButton("Marcar Todos")
        uncheck_all = QPushButton("Desmarcar Todos")
        check_all.clicked.connect(lambda: self.set_all_checks(Qt.CheckState.Checked))
        uncheck_all.clicked.connect(lambda: self.set_all_checks(Qt.CheckState.Unchecked))
        self.content_entry = QLineEdit()
        self.content_entry.setPlaceholderText("Marcar a partir do conteúdo:")
        search_btn = QPushButton("Buscar e Aplicar")
        search_btn.clicked.connect(self.search_and_mark_from_content)
        controls.addWidget(check_all)
        controls.addWidget(uncheck_all)
        controls.addSpacing(12)
        controls.addWidget(QLabel("Marcar a partir do conteúdo:"))
        controls.addWidget(self.content_entry, 1)
        controls.addWidget(search_btn)
        results_layout.addLayout(controls)

        self.marker_tree = MarkerTree()
        self.marker_tree.setHeaderLabels(["Documento"])
        self.marker_tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.marker_tree.itemDoubleClicked.connect(lambda item, col: self.preview_item(item))
        self.marker_tree.itemChanged.connect(lambda item, col: self.update_size_estimate())
        results_layout.addWidget(self.marker_tree, 1)
        root.addWidget(results_group, 1)

        save_group = QGroupBox("4. Opções de Salvamento")
        save_layout = QHBoxLayout(save_group)
        self.size_label = QLabel("Tamanho estimado: 0 KB")
        self.size_label.setStyleSheet("color: #175cd3;")
        self.radio_single = QRadioButton("Salvar em um arquivo único")
        self.radio_separate = QRadioButton("Salvar cada documento separadamente")
        self.radio_single.setChecked(True)
        self.save_group = QButtonGroup(self)
        self.save_group.addButton(self.radio_single)
        self.save_group.addButton(self.radio_separate)
        save_layout.addWidget(self.size_label)
        save_layout.addStretch(1)
        save_layout.addWidget(self.radio_single)
        save_layout.addWidget(self.radio_separate)
        root.addWidget(save_group)

        actions = QHBoxLayout()
        save_btn = QPushButton("Salvar PDF(s)")
        text_btn = QPushButton("Extrair Texto Selecionado")
        folder_btn = QPushButton("Processar Pasta...")
        clear_btn = QPushButton("Limpar")
        save_btn.clicked.connect(self.execute_extraction)
        text_btn.clicked.connect(self.execute_text_extraction)
        folder_btn.clicked.connect(self.process_extraction_folder)
        clear_btn.clicked.connect(self.clear_all)
        actions.addWidget(save_btn)
        actions.addWidget(text_btn)
        actions.addWidget(folder_btn)
        actions.addStretch(1)
        actions.addWidget(clear_btn)
        root.addLayout(actions)

    def _build_split_tab(self):
        root = QVBoxLayout(self.tab_split)
        group = QGroupBox("1. Selecionar PDF para Dividir")
        row = QHBoxLayout(group)
        btn = QPushButton("Abrir PDF")
        btn.clicked.connect(self.open_pdf_for_split)
        self.split_label = QLabel("Nenhum arquivo selecionado.")
        self.split_label.setStyleSheet("color: #b42318;")
        row.addWidget(btn)
        row.addWidget(self.split_label, 1)
        root.addWidget(group)

        options = QGroupBox("2. Definir Opções de Divisão")
        form = QFormLayout(options)
        self.chunk_spin = QSpinBox()
        self.chunk_spin.setRange(1, 100000)
        self.chunk_spin.setValue(100)
        self.chunk_spin.valueChanged.connect(self.update_split_info)
        self.split_info = QLabel("Selecione um PDF para calcular a divisão.")
        self.split_info.setStyleSheet("color: #175cd3;")
        form.addRow("Dividir a cada", self.chunk_spin)
        form.addRow("", QLabel("páginas."))
        form.addRow(self.split_info)
        root.addWidget(options)

        actions = QHBoxLayout()
        current_btn = QPushButton("Dividir PDF Atual")
        folder_btn = QPushButton("Dividir Pasta...")
        current_btn.clicked.connect(self.execute_split)
        folder_btn.clicked.connect(self.process_split_folder)
        actions.addWidget(current_btn)
        actions.addWidget(folder_btn)
        actions.addStretch(1)
        root.addLayout(actions)
        root.addStretch(1)

    def _build_acts_tab(self):
        root = QVBoxLayout(self.tab_acts)
        group = QGroupBox("1. Selecionar PDF do Processo")
        row = QHBoxLayout(group)
        btn = QPushButton("Abrir PDF")
        btn.clicked.connect(self.open_pdf_for_acts)
        self.acts_label = QLabel("Nenhum arquivo selecionado.")
        self.acts_label.setStyleSheet("color: #b42318;")
        row.addWidget(btn)
        row.addWidget(self.acts_label, 1)
        root.addWidget(group)

        options = QGroupBox("2. Opções de Extração")
        form = QFormLayout(options)
        self.acts_spin = QSpinBox()
        self.acts_spin.setRange(1, 100)
        self.acts_spin.setValue(5)
        line = QHBoxLayout()
        line.addWidget(QLabel("Extrair os últimos"))
        line.addWidget(self.acts_spin)
        line.addWidget(QLabel("atos processuais."))
        line.addStretch(1)
        form.addRow(line)
        info = QLabel("Atos incluem: Despacho, Decisão, Sentença, Ata, Acórdão, Voto.")
        info.setStyleSheet("color: #175cd3;")
        form.addRow(info)
        root.addWidget(options)

        actions = QHBoxLayout()
        current_btn = QPushButton("Extrair Atos do PDF Atual")
        folder_btn = QPushButton("Processar Pasta (Atos)...")
        current_btn.clicked.connect(self.execute_recent_acts)
        folder_btn.clicked.connect(self.process_acts_folder)
        actions.addWidget(current_btn)
        actions.addWidget(folder_btn)
        actions.addStretch(1)
        root.addLayout(actions)
        root.addStretch(1)

    # ---------- genérico / tarefas ----------
    def show_about(self):
        AboutDialog(self).exec()

    def _error(self, title: str, text: str):
        QMessageBox.critical(self, title, text)

    def _run_task(self, title: str, fn: Callable, args: tuple, on_result: Callable, on_cancelled: Callable | None = None):
        if self.active_worker is not None:
            QMessageBox.warning(self, "Aviso", "Já existe uma operação em andamento.")
            return
        dialog = ProgressDialog(title, self)
        worker = TaskWorker(fn, *args)
        self.active_worker = worker
        self.progress_dialog = dialog
        dialog.set_cancel_callback(worker.cancel)
        worker.signals.progress.connect(dialog.update_progress)
        worker.signals.result.connect(on_result)
        worker.signals.cancelled.connect(on_cancelled or (lambda: QMessageBox.information(self, "Cancelado", "A operação foi cancelada.")))
        worker.signals.error.connect(lambda trace: self._error("Erro", trace.splitlines()[-1] if trace else "Erro desconhecido."))

        def finish():
            dialog.accept()
            self.active_worker = None
            self.progress_dialog = None

        worker.signals.finished.connect(finish)
        dialog.show()
        self.thread_pool.start(worker)

    @staticmethod
    def _passthrough_worker(fn, *fn_args, progress, cancelled):
        return fn(*fn_args, progress=progress, cancelled=cancelled)

    # ---------- extração por peças ----------
    def open_pdf_for_extraction(self):
        path, _ = QFileDialog.getOpenFileName(self, "Selecione um PDF", "", "Arquivos PDF (*.pdf)")
        if not path:
            return
        try:
            markers, total = load_markers(path)
            self.current_pdf_path = path
            self.total_pages = total
            self.total_pdf_size = os.path.getsize(path)
            self.all_markers = markers
            self.pdf_label.setText(f"{path} ({total} páginas)")
            self.pdf_label.setStyleSheet("color: #067647;")
            self.view_all_btn.setEnabled(bool(markers))
            self.refresh_extract_results()
            if not markers:
                QMessageBox.information(self, "Informação", "Nenhum marcador encontrado.")
        except Exception as exc:
            self._error("Erro", f"Não foi possível carregar marcadores ou páginas.\n{exc}")

    def add_filter(self):
        text = self.filter_entry.text().strip()
        if not text:
            return
        if text not in self.active_filters:
            self.active_filters.append(text)
            self._rebuild_badges()
            self.refresh_extract_results()
        self.filter_entry.clear()

    def _rebuild_badges(self):
        while self.badge_layout.count():
            item = self.badge_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        for value in self.active_filters:
            badge = QFrame()
            badge.setStyleSheet("QFrame { background: #e8e8e8; border: 1px solid #c8c8c8; border-radius: 10px; } QLabel { border: 0; } QPushButton { border: 0; font-weight: bold; }")
            row = QHBoxLayout(badge)
            row.setContentsMargins(8, 2, 4, 2)
            label = QLabel(value)
            close = QPushButton("×")
            close.setFixedWidth(22)
            close.clicked.connect(lambda _=False, v=value: self.remove_filter(v))
            row.addWidget(label)
            row.addWidget(close)
            self.badge_layout.addWidget(badge)
        self.badge_layout.addStretch(1)

    def remove_filter(self, text: str):
        if text in self.active_filters:
            self.active_filters.remove(text)
            self._rebuild_badges()
            self.refresh_extract_results()

    def refresh_extract_results(self):
        self.marker_tree.blockSignals(True)
        self.marker_tree.clear()
        found = filter_markers(self.all_markers, self.active_filters, self.case_insensitive.isChecked())
        for marker in found:
            item = QTreeWidgetItem([marker.display_text])
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(0, Qt.CheckState.Unchecked)
            item.setData(0, MARKER_ROLE, marker)
            self.marker_tree.addTopLevelItem(item)
        self.marker_tree.blockSignals(False)
        self.update_size_estimate()

    def selected_markers(self) -> list[Marker]:
        result = []
        for i in range(self.marker_tree.topLevelItemCount()):
            item = self.marker_tree.topLevelItem(i)
            if item.checkState(0) == Qt.CheckState.Checked:
                marker = item.data(0, MARKER_ROLE)
                if isinstance(marker, Marker):
                    result.append(marker)
        return result

    def set_all_checks(self, state: Qt.CheckState):
        self.marker_tree.blockSignals(True)
        for i in range(self.marker_tree.topLevelItemCount()):
            self.marker_tree.topLevelItem(i).setCheckState(0, state)
        self.marker_tree.blockSignals(False)
        self.update_size_estimate()

    def update_size_estimate(self):
        markers = self.selected_markers()
        if not markers or self.total_pages <= 0:
            self.size_label.setText("Tamanho estimado: 0 KB")
            return
        avg = self.total_pdf_size / self.total_pages
        estimated = avg * len(unique_pages(markers))
        self.size_label.setText(f"Tamanho estimado: {format_size(estimated)}")

    def preview_item(self, item: QTreeWidgetItem):
        marker = item.data(0, MARKER_ROLE)
        if not self.current_pdf_path or not isinstance(marker, Marker):
            self._error("Erro", "Não foi possível encontrar os dados para este marcador.")
            return
        PreviewDialog(self.current_pdf_path, marker.pages, marker.title, self).exec()

    def view_all_markers(self):
        if not self.all_markers:
            QMessageBox.information(self, "Informação", "Nenhum marcador encontrado.")
            return
        dialog = QDialogList("Todos os Marcadores", [m.display_text for m in self.all_markers], self)
        dialog.exec()

    def search_and_mark_from_content(self):
        if not self.current_pdf_path:
            QMessageBox.warning(self, "Erro de Leitura", "Não foi possível ler o PDF para iniciar a busca.")
            return
        query = self.content_entry.text().strip()
        if not query:
            QMessageBox.warning(self, "Aviso", "Por favor, insira um texto para buscar.")
            return

        def done(page_index):
            if page_index is None:
                QMessageBox.information(self, "Não Encontrado", "O texto não foi encontrado no conteúdo do PDF.")
                return
            marker = next((m for m in self.all_markers if m.start_page <= page_index <= m.end_page), None)
            if marker is None:
                QMessageBox.warning(self, "Aviso", f"O texto foi encontrado na página {page_index + 1}, mas esta página não corresponde a nenhum marcador na lista.")
                return
            found_index = None
            for i in range(self.marker_tree.topLevelItemCount()):
                if self.marker_tree.topLevelItem(i).data(0, MARKER_ROLE) == marker:
                    found_index = i
                    break
            if found_index is None:
                QMessageBox.warning(self, "Aviso", "O marcador correspondente não está visível na lista (pode ter sido filtrado).")
                return
            self.marker_tree.blockSignals(True)
            for i in range(found_index, self.marker_tree.topLevelItemCount()):
                self.marker_tree.topLevelItem(i).setCheckState(0, Qt.CheckState.Checked)
            self.marker_tree.blockSignals(False)
            self.update_size_estimate()
            QMessageBox.information(self, "Sucesso", f"Seleção aplicada a partir do documento '{marker.title}'.")

        self._run_task("Buscando Conteúdo...", self._worker_find_text, (self.current_pdf_path, query), done)

    @staticmethod
    def _worker_find_text(path, query, progress, cancelled):
        return find_text_page(path, query, progress, cancelled)

    def execute_extraction(self):
        if not self.current_pdf_path:
            QMessageBox.warning(self, "Aviso", "Nenhum arquivo selecionado.")
            return
        docs = self.selected_markers()
        if not docs:
            self._error("Erro", "Nenhum documento válido selecionado para extrair.")
            return
        try:
            if self.radio_single.isChecked():
                path, _ = QFileDialog.getSaveFileName(self, "Salvar PDF", "", "Arquivos PDF (*.pdf)")
                if not path:
                    return
                if not path.lower().endswith(".pdf"):
                    path += ".pdf"
                save_pages_as_pdf(self.current_pdf_path, unique_pages(docs), path, docs)
                QMessageBox.information(self, "Sucesso", f"PDF salvo em:\n{path}")
            else:
                out_dir = QFileDialog.getExistingDirectory(self, "Selecione a pasta para salvar")
                if not out_dir:
                    return
                successes = failures = 0
                for marker in docs:
                    out = Path(out_dir) / f"{sanitize_filename(marker.title)}.pdf"
                    try:
                        save_pages_as_pdf(self.current_pdf_path, marker.pages, out, [marker])
                        successes += 1
                    except Exception:
                        failures += 1
                QMessageBox.information(self, "Concluído", f"Sucessos: {successes}\nFalhas: {failures}")
        except Exception as exc:
            self._error("Erro", str(exc))

    def execute_text_extraction(self):
        if not self.current_pdf_path:
            QMessageBox.warning(self, "Aviso", "Nenhum arquivo selecionado.")
            return
        docs = self.selected_markers()
        if not docs:
            self._error("Erro", "Nenhum documento válido selecionado para extrair texto.")
            return
        pages = unique_pages(docs)
        if not pages:
            QMessageBox.warning(self, "Aviso", "Nenhuma página encontrada para os itens selecionados.")
            return

        def done(text):
            if not text.strip():
                QMessageBox.warning(self, "Aviso", "Nenhum texto pôde ser extraído das páginas selecionadas.")
                return
            TextViewerDialog(text, self).exec()

        self._run_task("Extraindo Texto...", self._worker_extract_text, (self.current_pdf_path, pages), done)

    @staticmethod
    def _worker_extract_text(path, pages, progress, cancelled):
        return extract_text_from_pages(path, pages, progress, cancelled)

    def process_extraction_folder(self):
        selected = self.selected_markers()
        if not selected:
            QMessageBox.warning(
                self,
                "Aviso",
                "Selecione ao menos um documento na lista antes de processar uma pasta.",
            )
            return
        selected_titles = [marker.title for marker in selected]
        in_dir = QFileDialog.getExistingDirectory(self, "Selecione a Pasta de Entrada")
        if not in_dir:
            return
        out_dir = QFileDialog.getExistingDirectory(self, "Selecione a Pasta de Saída")
        if not out_dir:
            return
        pdfs = list_pdf_files(in_dir)
        if not pdfs:
            QMessageBox.warning(self, "Aviso", "Nenhum PDF encontrado na pasta.")
            return

        def done(count):
            QMessageBox.information(self, "Processamento em Lote", f"Processo finalizado!\nDocumentos extraídos: {count}")

        self._run_task(
            "Processando Pasta...",
            self._worker_batch_extract,
            (pdfs, Path(out_dir), selected_titles),
            done,
        )

    @staticmethod
    def _worker_batch_extract(pdfs, out_dir, selected_titles, progress, cancelled):
        successes = 0
        total = len(pdfs)
        for index, path in enumerate(pdfs, 1):
            if cancelled():
                raise InterruptedError
            progress(index, total, f"Processando {path.name}...")
            try:
                markers, _ = load_markers(path)
                docs = markers_by_titles(markers, selected_titles)
                if not docs:
                    continue
                output = out_dir / f"{path.stem}_extraido.pdf"
                save_pages_as_pdf(path, unique_pages(docs), output, docs)
                successes += len(docs)
            except Exception:
                continue
        return successes

    def save_filters(self):
        if not self.active_filters:
            QMessageBox.warning(self, "Aviso", "Não há filtros para salvar.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Salvar Filtros", "", "JSON files (*.json)")
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        try:
            Path(path).write_text(json.dumps(self.active_filters, ensure_ascii=False, indent=2), encoding="utf-8")
            QMessageBox.information(self, "Sucesso", f"Filtros salvos em: {path}")
        except Exception as exc:
            self._error("Erro", f"Erro ao salvar filtros: {exc}")

    def load_filters(self):
        path, _ = QFileDialog.getOpenFileName(self, "Carregar Filtros", "", "JSON files (*.json)")
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
                raise ValueError("Formato de filtros inválido.")
            self.active_filters = list(dict.fromkeys(x.strip() for x in data if x.strip()))
            self._rebuild_badges()
            self.refresh_extract_results()
            QMessageBox.information(self, "Sucesso", f"Filtros carregados de: {path}")
        except Exception as exc:
            self._error("Erro", f"Erro ao carregar filtros: {exc}")

    def clear_all(self):
        self.current_pdf_path = None
        self.total_pdf_size = 0
        self.total_pages = 0
        self.all_markers.clear()
        self.active_filters.clear()
        self.pdf_label.setText("Nenhum arquivo selecionado.")
        self.pdf_label.setStyleSheet("color: #b42318;")
        self.view_all_btn.setEnabled(False)
        self.filter_entry.clear()
        self.content_entry.clear()
        self._rebuild_badges()
        self.marker_tree.clear()
        self.update_size_estimate()

    # ---------- divisão ----------
    def open_pdf_for_split(self):
        path, _ = QFileDialog.getOpenFileName(self, "Selecione um PDF", "", "Arquivos PDF (*.pdf)")
        if not path:
            return
        try:
            from pypdf import PdfReader
            total = len(PdfReader(path).pages)
            self.split_pdf_path = path
            self.split_total_pages = total
            self.split_label.setText(f"{path} ({total} páginas)")
            self.split_label.setStyleSheet("color: #067647;")
            self.update_split_info()
        except Exception as exc:
            self._error("Erro", f"Não foi possível abrir o arquivo.\nErro: {exc}")

    def update_split_info(self):
        if not self.split_pdf_path or self.split_total_pages <= 0:
            self.split_info.setText("Selecione um PDF para calcular a divisão.")
            return
        chunk = self.chunk_spin.value()
        count = math.ceil(self.split_total_pages / chunk)
        self.split_info.setText(f"Isso criará {count} arquivos.")

    def execute_split(self):
        if not self.split_pdf_path:
            QMessageBox.warning(self, "Aviso", "Nenhum arquivo selecionado.")
            return
        out_dir = QFileDialog.getExistingDirectory(self, "Selecione a pasta para salvar")
        if not out_dir:
            return
        chunk = self.chunk_spin.value()

        def done(outputs):
            QMessageBox.information(self, "Divisão Concluída", f"Processo finalizado!\nArquivos criados: {len(outputs)}")

        self._run_task("Dividindo PDF...", self._worker_split, (self.split_pdf_path, out_dir, chunk), done)

    @staticmethod
    def _worker_split(path, out_dir, chunk, progress, cancelled):
        return split_pdf(path, out_dir, chunk, progress, cancelled)

    def process_split_folder(self):
        in_dir = QFileDialog.getExistingDirectory(self, "Selecione a Pasta de Entrada")
        if not in_dir:
            return
        out_dir = QFileDialog.getExistingDirectory(self, "Selecione a Pasta de Saída")
        if not out_dir:
            return
        pdfs = list_pdf_files(in_dir)
        if not pdfs:
            QMessageBox.warning(self, "Aviso", "Nenhum PDF encontrado.")
            return

        def done(total_created):
            QMessageBox.information(self, "Divisão de Pasta Concluída", f"Total de arquivos criados: {total_created}")

        self._run_task("Dividindo Pasta...", self._worker_split_folder, (pdfs, Path(out_dir), self.chunk_spin.value()), done)

    @staticmethod
    def _worker_split_folder(pdfs, out_dir, chunk, progress, cancelled):
        total_created = 0
        total = len(pdfs)
        for index, path in enumerate(pdfs, 1):
            if cancelled():
                raise InterruptedError
            progress(index, total, f"Dividindo {path.name}...")
            try:
                outputs = split_pdf(path, out_dir, chunk, cancelled=cancelled)
                total_created += len(outputs)
            except Exception:
                continue
        return total_created

    # ---------- atos recentes ----------
    def open_pdf_for_acts(self):
        path, _ = QFileDialog.getOpenFileName(self, "Selecione um PDF", "", "Arquivos PDF (*.pdf)")
        if not path:
            return
        try:
            from pypdf import PdfReader
            total = len(PdfReader(path).pages)
            self.acts_pdf_path = path
            self.acts_total_pages = total
            self.acts_label.setText(f"{path} ({total} páginas)")
            self.acts_label.setStyleSheet("color: #067647;")
        except Exception as exc:
            self._error("Erro", f"Não foi possível abrir o arquivo.\nErro: {exc}")

    def execute_recent_acts(self):
        if not self.acts_pdf_path:
            QMessageBox.warning(self, "Aviso", "Nenhum arquivo selecionado.")
            return
        source = Path(self.acts_pdf_path)
        out_path = source.with_name(f"{source.stem}_atos_recentes.pdf")
        try:
            created, msg = extract_recent_acts(source, out_path, self.acts_spin.value())
            if created:
                QMessageBox.information(self, "Sucesso", f"PDF salvo com sucesso.\n{msg}\n\n{out_path}")
            else:
                QMessageBox.information(self, "Informação", f"Não foi necessário criar um novo arquivo.\n{msg}")
        except Exception as exc:
            self._error("Erro", str(exc))

    def process_acts_folder(self):
        in_dir = QFileDialog.getExistingDirectory(self, "Selecione a Pasta de Entrada")
        if not in_dir:
            return
        out_dir = QFileDialog.getExistingDirectory(self, "Selecione a Pasta de Saída")
        if not out_dir:
            return
        pdfs = list_pdf_files(in_dir)
        if not pdfs:
            QMessageBox.warning(self, "Aviso", "Nenhum PDF encontrado.")
            return

        def done(count):
            QMessageBox.information(self, "Processamento Concluído", f"Novos arquivos criados: {count}")

        self._run_task("Processando Pasta (Atos)...", self._worker_acts_folder, (pdfs, Path(out_dir), self.acts_spin.value()), done)

    @staticmethod
    def _worker_acts_folder(pdfs, out_dir, qty, progress, cancelled):
        total_created = 0
        total = len(pdfs)
        for index, path in enumerate(pdfs, 1):
            if cancelled():
                raise InterruptedError
            progress(index, total, f"Analisando {path.name}...")
            out = out_dir / f"{path.stem}_atos_recentes.pdf"
            try:
                created, _ = extract_recent_acts(path, out, qty)
                if created:
                    total_created += 1
            except Exception:
                continue
        return total_created

    def closeEvent(self, event: QCloseEvent):
        if self.active_worker is not None:
            answer = QMessageBox.question(self, "Confirmar Cancelamento", "Tem certeza que deseja cancelar a operação atual?")
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.active_worker.cancel()
        event.accept()


class QDialogList(QFrame):
    """Wrapper simples para manter a criação da lista isolada sem poluir MainWindow."""

    # É um QDialog em comportamento, criado dinamicamente para reduzir imports repetidos.
    def __new__(cls, title, items, parent=None):
        from PySide6.QtWidgets import QDialog, QListWidget
        dialog = QDialog(parent)
        dialog.setWindowTitle(title)
        dialog.resize(600, 400)
        layout = QVBoxLayout(dialog)
        widget = QListWidget()
        widget.addItems(items)
        layout.addWidget(widget)
        close = QPushButton("Fechar")
        close.clicked.connect(dialog.accept)
        layout.addWidget(close, alignment=Qt.AlignmentFlag.AlignRight)
        return dialog
