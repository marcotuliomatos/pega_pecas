from __future__ import annotations

import json
import math
import os
from pathlib import Path
from typing import Callable

from PySide6.QtCore import Qt, QThreadPool
from PySide6.QtGui import QCloseEvent, QIcon
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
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
    QStyle,
    QSpinBox,
    QComboBox,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import __version__
from .dialogs import ASSET_DIR, PreviewDialog, ProgressDialog, TextViewerDialog
from .file_dialogs import RememberingFileDialogs
from .models import Marker
from .platform_utils import list_pdf_files
from .pdf_utils import (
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
    @staticmethod
    def _toggle_item(item: QTreeWidgetItem):
        state = Qt.CheckState.Unchecked if item.checkState(0) == Qt.CheckState.Checked else Qt.CheckState.Checked
        item.setCheckState(0, state)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            pos = event.position().toPoint()
            item = self.itemAt(pos)
            index = self.indexAt(pos)
            if item is not None and index.isValid():
                # O próprio Qt já alterna o checkbox quando o indicador é clicado.
                # Fora dele, fazemos o toggle manualmente para que clicar no texto
                # ou em qualquer outra parte da linha também alterne o estado.
                rect = self.visualRect(index)
                indicator_width = self.style().pixelMetric(QStyle.PixelMetric.PM_IndicatorWidth)
                spacing = self.style().pixelMetric(QStyle.PixelMetric.PM_CheckBoxLabelSpacing)
                indicator_right = rect.left() + indicator_width + spacing + 4
                if pos.x() > indicator_right:
                    self._toggle_item(item)
        super().mousePressEvent(event)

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
        self.setWindowTitle(f"Pega Peças v{__version__}")
        self.resize(980, 820)
        self.setMinimumSize(850, 700)
        icon_path = ASSET_DIR / "logo.png"
        if icon_path.exists():
            self.setWindowIcon(QIcon(str(icon_path)))

        self.file_dialogs = RememberingFileDialogs()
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
        self._build_ui()

    # ---------- estrutura visual ----------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        self.tab_extract = QWidget()
        self.tab_split = QWidget()
        self.tabs.addTab(self.tab_extract, "Extração de Peças")
        self.tabs.addTab(self.tab_split, "Divisão por Páginas")
        self._build_extract_tab()
        self._build_split_tab()
        self._build_about_tab()

    def _build_about_tab(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        icon = QLabel()
        icon.setPixmap(self.windowIcon().pixmap(96, 96))
        layout.addWidget(icon)
        layout.addWidget(QLabel(f"<b>Pega Peças v{__version__}</b>"))
        description = QLabel(
            "Selecione peças pelos marcadores de um PDF, visualize as páginas e "
            "extraia documentos ou texto. Você também pode dividir PDFs em blocos de páginas."
        )
        description.setWordWrap(True)
        layout.addWidget(description)
        layout.addWidget(QLabel("Os documentos são processados no seu computador."))
        contact = QGroupBox("Contato")
        details = QVBoxLayout(contact)
        details.addWidget(QLabel("Marco Matos"))
        email = "marco.matos@tjpi.jus.br"
        link = QLabel(f'<a href="mailto:{email}">{email}</a>')
        link.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
        link.setOpenExternalLinks(True)
        details.addWidget(link)
        layout.addWidget(contact)
        layout.addStretch()
        self.tabs.addTab(tab, "Sobre")

    def _build_extract_tab(self):
        root = QVBoxLayout(self.tab_extract)

        open_group = QGroupBox("1. Abrir Arquivo (para extração)")
        open_layout = QHBoxLayout(open_group)
        open_btn = QPushButton("Abrir PDF")
        open_btn.clicked.connect(self.open_pdf_for_extraction)
        self.pdf_label = QLabel("Nenhum arquivo selecionado.")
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

        quantity_line = QHBoxLayout()
        self.limit_documents = QCheckBox("Somente os")
        self.limit_spin = QSpinBox()
        self.limit_spin.setRange(1, 100000)
        self.limit_spin.setValue(5)
        self.limit_position = QComboBox()
        self.limit_position.addItems(["primeiros", "últimos"])
        quantity_line.addWidget(self.limit_documents)
        quantity_line.addWidget(self.limit_spin)
        quantity_line.addWidget(self.limit_position)
        quantity_line.addWidget(QLabel("documentos"))
        quantity_line.addStretch(1)
        fl.addLayout(quantity_line)

        self.limit_spin.setEnabled(False)
        self.limit_position.setEnabled(False)
        self.limit_documents.toggled.connect(self.limit_spin.setEnabled)
        self.limit_documents.toggled.connect(self.limit_position.setEnabled)
        self.limit_documents.toggled.connect(self.refresh_extract_results)
        self.limit_spin.valueChanged.connect(self.refresh_extract_results)
        self.limit_position.currentTextChanged.connect(self.refresh_extract_results)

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
        self.marker_tree.setRootIsDecorated(False)
        self.marker_tree.setItemsExpandable(False)
        self.marker_tree.setSelectionMode(QTreeWidget.SelectionMode.ExtendedSelection)
        self.marker_tree.itemDoubleClicked.connect(lambda item, col: self.preview_item(item))
        self.marker_tree.itemChanged.connect(lambda item, col: self.update_size_estimate())
        results_layout.addWidget(self.marker_tree, 1)
        root.addWidget(results_group, 1)

        save_group = QGroupBox("4. Opções de Salvamento")
        save_layout = QHBoxLayout(save_group)
        self.size_label = QLabel("Tamanho estimado: 0 KB")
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
        row.addWidget(btn)
        row.addWidget(self.split_label, 1)
        root.addWidget(group)

        options = QGroupBox("2. Definir Opções de Divisão")
        options_layout = QVBoxLayout(options)
        split_row = QHBoxLayout()
        split_row.addWidget(QLabel("Dividir a cada"))
        self.chunk_spin = QSpinBox()
        self.chunk_spin.setRange(1, 100000)
        self.chunk_spin.setValue(100)
        self.chunk_spin.valueChanged.connect(self.update_split_info)
        split_row.addWidget(self.chunk_spin)
        split_row.addWidget(QLabel("páginas."))
        split_row.addStretch(1)
        options_layout.addLayout(split_row)
        self.split_info = QLabel("Selecione um PDF para calcular a divisão.")
        options_layout.addWidget(self.split_info)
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

    # ---------- genérico / tarefas ----------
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

    # ---------- extração de peças ----------
    def open_pdf_for_extraction(self):
        path = self.file_dialogs.open_file(
            self, "Selecione um PDF", "extract/open_pdf", "Arquivos PDF (*.pdf)"
        )
        if not path:
            return
        try:
            markers, total = load_markers(path)
            self.current_pdf_path = path
            self.total_pages = total
            self.total_pdf_size = os.path.getsize(path)
            self.all_markers = markers
            self.pdf_label.setText(f"{path} ({total} páginas)")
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
        limit_count = self.limit_spin.value() if self.limit_documents.isChecked() else None
        found = filter_markers(
            self.all_markers,
            self.active_filters,
            self.case_insensitive.isChecked(),
            limit_count=limit_count,
            limit_position=self.limit_position.currentText(),
        )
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

    def _apply_selection_from_marker(self, marker: Marker):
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

    def search_and_mark_from_content(self):
        if not self.current_pdf_path:
            QMessageBox.warning(self, "Erro de Leitura", "Não foi possível ler o PDF para iniciar a busca.")
            return
        query = self.content_entry.text().strip()
        if not query:
            QMessageBox.warning(self, "Aviso", "Por favor, insira um texto para buscar.")
            return

        # Índices/cabeçalhos costumam reproduzir os títulos de peças futuras. Se o
        # texto pesquisado já identifica inequivocamente um marcador visível,
        # preferimos esse marcador em vez de uma ocorrência anterior no índice.
        folded_query = query.casefold()
        visible_markers = [
            self.marker_tree.topLevelItem(i).data(0, MARKER_ROLE)
            for i in range(self.marker_tree.topLevelItemCount())
        ]
        title_match = next(
            (m for m in visible_markers if isinstance(m, Marker) and folded_query in m.title.casefold()),
            None,
        )
        if title_match is not None:
            self._apply_selection_from_marker(title_match)
            return

        def done(page_index):
            if page_index is None:
                QMessageBox.information(self, "Não Encontrado", "O texto não foi encontrado no conteúdo do PDF.")
                return
            marker = next((m for m in self.all_markers if m.start_page <= page_index <= m.end_page), None)
            if marker is None:
                QMessageBox.warning(self, "Aviso", f"O texto foi encontrado na página {page_index + 1}, mas esta página não corresponde a nenhum marcador na lista.")
                return
            self._apply_selection_from_marker(marker)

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
        source = self.current_pdf_path
        if self.radio_single.isChecked():
            path = self.file_dialogs.save_file(
                self, "Salvar PDF", "extract/save_pdf", "Arquivos PDF (*.pdf)", default_suffix="pdf"
            )
            if not path:
                return
            confirmed_destination = path.lower().endswith(".pdf") and Path(path).exists()
            if not path.lower().endswith(".pdf"):
                path += ".pdf"

            def write_single(progress, cancelled):
                if cancelled():
                    raise InterruptedError
                progress(0, 0, "Salvando PDF...")
                return save_pages_as_pdf(source, unique_pages(docs), path, docs,
                                         replace=confirmed_destination, cancelled=cancelled)

            self._run_task("Salvando PDF...", write_single, (), lambda out: QMessageBox.information(
                self, "Sucesso", f"PDF salvo em:\n{out}"
            ))
            return

        folder = self.file_dialogs.existing_directory(self, "Selecione a pasta para salvar", "extract/save_pdf")
        if not folder:
            return

        def write_separate(progress, cancelled):
            successes = 0
            errors = []
            for index, marker in enumerate(docs, 1):
                if cancelled():
                    raise InterruptedError
                progress(index, len(docs), f"Salvando peça {index} de {len(docs)}...")
                out = Path(folder) / f"{sanitize_filename(marker.title)}.pdf"
                try:
                    save_pages_as_pdf(source, marker.pages, out, [marker], cancelled=cancelled)
                    successes += 1
                except InterruptedError:
                    raise
                except Exception as exc:
                    errors.append(f"{out.name}: {exc}")
            return successes, errors

        self._run_task("Salvando peças...", write_separate, (), self._show_batch_result)

    def _show_batch_result(self, result):
        count, errors = result
        message = f"Total concluído: {count}"
        if errors:
            dialog = QMessageBox(self)
            dialog.setIcon(QMessageBox.Icon.Warning)
            dialog.setWindowTitle("Processamento com falhas")
            dialog.setText(f"{message}\nFalhas: {len(errors)}")
            dialog.setDetailedText("\n".join(errors))
            dialog.exec()
        else:
            QMessageBox.information(self, "Processamento concluído", message)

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
        in_dir = self.file_dialogs.existing_directory(
            self, "Selecione a Pasta de Entrada", "extract/batch_input"
        )
        if not in_dir:
            return
        out_dir = self.file_dialogs.existing_directory(
            self, "Selecione a Pasta de Saída", "extract/batch_output"
        )
        if not out_dir:
            return
        pdfs = list_pdf_files(in_dir)
        if not pdfs:
            QMessageBox.warning(self, "Aviso", "Nenhum PDF encontrado na pasta.")
            return

        self._run_task(
            "Processando Pasta...",
            self._worker_batch_extract,
            (pdfs, Path(out_dir), selected_titles),
            self._show_batch_result,
        )

    @staticmethod
    def _worker_batch_extract(pdfs, out_dir, selected_titles, progress, cancelled):
        successes = 0
        errors = []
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
            except Exception as exc:
                errors.append(f"{path.name}: {exc}")
        return successes, errors

    def save_filters(self):
        if not self.active_filters and not self.limit_documents.isChecked():
            QMessageBox.warning(self, "Aviso", "Não há filtros para salvar.")
            return
        path = self.file_dialogs.save_file(
            self,
            "Salvar Filtros",
            "filters/save",
            "Arquivos JSON (*.json)",
            default_suffix="json",
        )
        if not path:
            return
        if not path.lower().endswith(".json"):
            path += ".json"
        payload = {
            "filters": self.active_filters,
            "case_insensitive": self.case_insensitive.isChecked(),
            "limit": {
                "enabled": self.limit_documents.isChecked(),
                "count": self.limit_spin.value(),
                "position": self.limit_position.currentText(),
            },
        }
        try:
            Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            QMessageBox.information(self, "Sucesso", f"Filtros salvos em: {path}")
        except Exception as exc:
            self._error("Erro", f"Erro ao salvar filtros: {exc}")

    def load_filters(self):
        path = self.file_dialogs.open_file(
            self, "Carregar Filtros", "filters/load", "Arquivos JSON (*.json)"
        )
        if not path:
            return
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
            if isinstance(data, list):
                # Compatibilidade com os arquivos de filtro das versões anteriores.
                filters = data
                case_insensitive = self.case_insensitive.isChecked()
                limit = {}
            elif isinstance(data, dict):
                filters = data.get("filters", [])
                case_insensitive = data.get("case_insensitive", False)
                limit = data.get("limit", {})
                if not isinstance(limit, dict):
                    raise ValueError("Formato de filtros inválido.")
            else:
                raise ValueError("Formato de filtros inválido.")

            if not isinstance(filters, list) or not all(isinstance(x, str) for x in filters):
                raise ValueError("Formato de filtros inválido.")

            count = limit.get("count", self.limit_spin.value())
            position = limit.get("position", "primeiros")
            enabled = limit.get("enabled", False)
            if (type(case_insensitive) is not bool or type(enabled) is not bool
                    or type(count) is not int or not 1 <= count <= self.limit_spin.maximum()
                    or position not in ("primeiros", "últimos")):
                raise ValueError("Opções de filtro inválidas.")

            self.active_filters = list(dict.fromkeys(x.strip() for x in filters if x.strip()))
            self.case_insensitive.setChecked(case_insensitive)
            self.limit_spin.setValue(count)
            self.limit_position.setCurrentText(position)
            self.limit_documents.setChecked(enabled)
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
        self.view_all_btn.setEnabled(False)
        self.filter_entry.clear()
        self.content_entry.clear()
        self.limit_documents.setChecked(False)
        self.limit_spin.setValue(5)
        self.limit_position.setCurrentIndex(0)
        self._rebuild_badges()
        self.marker_tree.clear()
        self.update_size_estimate()

    # ---------- divisão ----------
    def open_pdf_for_split(self):
        path = self.file_dialogs.open_file(
            self, "Selecione um PDF", "split/open_pdf", "Arquivos PDF (*.pdf)"
        )
        if not path:
            return
        try:
            from pypdf import PdfReader
            total = len(PdfReader(path).pages)
            self.split_pdf_path = path
            self.split_total_pages = total
            self.split_label.setText(f"{path} ({total} páginas)")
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
        out_dir = self.file_dialogs.existing_directory(
            self, "Selecione a pasta para salvar", "split/save_pdf"
        )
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
        in_dir = self.file_dialogs.existing_directory(
            self, "Selecione a Pasta de Entrada", "split/batch_input"
        )
        if not in_dir:
            return
        out_dir = self.file_dialogs.existing_directory(
            self, "Selecione a Pasta de Saída", "split/batch_output"
        )
        if not out_dir:
            return
        pdfs = list_pdf_files(in_dir)
        if not pdfs:
            QMessageBox.warning(self, "Aviso", "Nenhum PDF encontrado.")
            return

        self._run_task("Dividindo Pasta...", self._worker_split_folder,
                       (pdfs, Path(out_dir), self.chunk_spin.value()), self._show_batch_result)

    @staticmethod
    def _worker_split_folder(pdfs, out_dir, chunk, progress, cancelled):
        total_created = 0
        errors = []
        total = len(pdfs)
        for index, path in enumerate(pdfs, 1):
            if cancelled():
                raise InterruptedError
            progress(index, total, f"Dividindo {path.name}...")
            try:
                outputs = split_pdf(path, out_dir, chunk, cancelled=cancelled)
                total_created += len(outputs)
            except InterruptedError:
                raise
            except Exception as exc:
                errors.append(f"{path.name}: {exc}")
        return total_created, errors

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
