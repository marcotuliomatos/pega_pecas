from pathlib import Path

from pypdf import PdfWriter

from pinca_pecas.pdf_utils import extract_recent_acts, load_markers, save_pages_as_pdf, split_pdf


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


def test_recent_acts(tmp_path: Path):
    src = tmp_path / "src.pdf"
    make_pdf(src)
    out = tmp_path / "acts.pdf"
    created, message = extract_recent_acts(src, out, 1)
    assert created
    assert out.exists()
    assert "página 7" in message


def test_list_pdf_files_case_insensitive(tmp_path: Path):
    from pinca_pecas.platform_utils import list_pdf_files

    (tmp_path / "a.pdf").write_bytes(b"")
    (tmp_path / "B.PDF").write_bytes(b"")
    (tmp_path / "c.PdF").write_bytes(b"")
    (tmp_path / "ignorar.txt").write_bytes(b"")

    assert [path.name for path in list_pdf_files(tmp_path)] == ["a.pdf", "B.PDF", "c.PdF"]
