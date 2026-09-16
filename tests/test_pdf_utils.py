from pathlib import Path

from pypdf import PdfWriter

from pinca_pecas.models import Marker
from pinca_pecas.pdf_utils import (
    filter_markers,
    load_markers,
    markers_by_titles,
    save_pages_as_pdf,
    split_pdf,
)


def make_pdf(path: Path):
    writer = PdfWriter()
    for _ in range(8):
        writer.add_blank_page(width=612, height=792)
    writer.add_outline_item("Petição Inicial", 0)
    writer.add_outline_item("Despacho", 2)
    writer.add_outline_item("Documento", 4)
    writer.add_outline_item("Sentença", 6)
    with path.open("wb") as f:
        writer.write(f)


def test_markers_and_save(tmp_path: Path):
    src = tmp_path / "src.pdf"
    make_pdf(src)
    markers, total = load_markers(src)
    assert total == 8
    assert [m.start_page for m in markers] == [0, 2, 4, 6]
    assert markers[0].end_page == 1
    out = tmp_path / "piece.pdf"
    save_pages_as_pdf(src, markers[1].pages, out, [markers[1]])
    assert out.exists()


def test_split(tmp_path: Path):
    src = tmp_path / "src.pdf"
    make_pdf(src)
    outputs = split_pdf(src, tmp_path / "parts", 3)
    assert len(outputs) == 3


def test_list_pdf_files_case_insensitive(tmp_path: Path):
    from pinca_pecas.platform_utils import list_pdf_files

    (tmp_path / "a.pdf").write_bytes(b"")
    (tmp_path / "B.PDF").write_bytes(b"")
    (tmp_path / "c.PdF").write_bytes(b"")
    (tmp_path / "ignorar.txt").write_bytes(b"")

    assert [path.name for path in list_pdf_files(tmp_path)] == ["a.pdf", "B.PDF", "c.PdF"]


def test_filter_markers_without_filters_returns_all():
    markers = [
        Marker("Petição Inicial", 0, 1),
        Marker("Despacho", 2, 3),
        Marker("Sentença", 4, 5),
    ]

    assert filter_markers(markers, [], False) == markers


def test_markers_by_titles_uses_checkbox_selection_as_batch_template():
    markers = [
        Marker("Petição Inicial", 0, 1),
        Marker("Despacho", 2, 3),
        Marker("Documento", 4, 5),
        Marker("Sentença", 6, 7),
    ]

    selected = markers_by_titles(markers, ["Despacho", "Sentença"])

    assert [marker.title for marker in selected] == ["Despacho", "Sentença"]


def test_filter_markers_quantity_precedes_text_filters():
    markers = [
        Marker("Cabeçalho", 0, 0),
        Marker("Procuração Autor", 1, 1),
        Marker("Documento", 2, 2),
        Marker("Procuração Réu", 3, 3),
    ]

    result = filter_markers(markers, ["Procuração"], True, limit_count=2, limit_position="primeiros")
    assert [marker.title for marker in result] == ["Procuração Autor"]

    result = filter_markers(markers, ["Procuração"], True, limit_count=2, limit_position="últimos")
    assert [marker.title for marker in result] == ["Procuração Réu"]


def test_text_filters_are_alternatives():
    markers = [
        Marker("Cabeçalho", 0, 0),
        Marker("Procuração", 1, 1),
        Marker("Sentença", 2, 2),
    ]
    result = filter_markers(markers, ["Cabe", "Sent"], True)
    assert [marker.title for marker in result] == ["Cabeçalho", "Sentença"]
