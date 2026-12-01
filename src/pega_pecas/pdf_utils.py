from __future__ import annotations

import math
import os
import re
import tempfile
from collections.abc import Callable, Iterable
from pathlib import Path

from pypdf import PdfReader, PdfWriter

from .models import Marker

ProgressCallback = Callable[[int, int, str], None]


def _walk_outline(reader: PdfReader, nodes: Iterable, depth: int = 0):
    """Percorre a árvore de bookmarks do pypdf preservando a ordem visual."""
    last_destination = None
    for node in nodes:
        if isinstance(node, list):
            # Em pypdf uma lista logo após um Destination representa seus filhos.
            yield from _walk_outline(reader, node, depth + 1)
            continue
        try:
            page = reader.get_destination_page_number(node)
        except Exception:
            # Entradas estranhas/corrompidas podem existir em PDFs reais.
            continue
        if page is None or page < 0:
            continue
        title = str(getattr(node, "title", "") or "").strip()
        if not title:
            title = f"Documento da página {page + 1}"
        last_destination = node
        yield title, int(page), depth


def load_markers(pdf_path: str | os.PathLike[str]) -> tuple[list[Marker], int]:
    """Lê bookmarks e converte cada um em um intervalo de páginas."""
    reader = PdfReader(str(pdf_path))
    total_pages = len(reader.pages)
    if total_pages == 0:
        return [], 0

    try:
        outline = reader.outline
    except Exception:
        outline = []

    raw = list(_walk_outline(reader, outline))
    # O original ordenava os marcadores pela página de início. Python sort é estável,
    # então bookmarks da mesma página mantêm a ordem em que aparecem no outline.
    raw.sort(key=lambda x: x[1])

    markers: list[Marker] = []
    next_start = total_pages
    previous_start = total_pages
    for title, start, depth in reversed(raw):
        if start >= total_pages:
            continue
        if start != previous_start:
            next_start = previous_start
            previous_start = start
        markers.append(Marker(title, start, next_start - 1, depth))
    markers.reverse()
    return markers, total_pages


def filter_markers(
    markers: Iterable[Marker],
    filters: Iterable[str],
    case_insensitive: bool,
    limit_count: int | None = None,
    limit_position: str = "primeiros",
) -> list[Marker]:
    """Aplica os filtros na mesma ordem em que aparecem na interface.

    O limitador por quantidade tem precedência: primeiro reduzimos a coleção
    aos N primeiros/últimos documentos e somente depois aplicamos os filtros
    textuais. Filtros textuais são alternativas entre si (OU), como no fluxo
    do programa original: cada termo representa um tipo de peça que pode ser
    incluído no resultado.
    """
    marker_list = list(markers)

    if limit_count is not None and limit_count > 0:
        count = min(limit_count, len(marker_list))
        if limit_position == "últimos":
            marker_list = marker_list[-count:] if count else []
        else:
            marker_list = marker_list[:count]

    needles = [f.strip() for f in filters if f and f.strip()]
    if not needles:
        return marker_list
    if case_insensitive:
        folded = [n.casefold() for n in needles]
        return [m for m in marker_list if any(n in m.title.casefold() for n in folded)]
    return [m for m in marker_list if any(n in m.title for n in needles)]


def markers_by_titles(markers: Iterable[Marker], titles: Iterable[str]) -> list[Marker]:
    """Retorna, na ordem do PDF, os marcadores cujos títulos foram selecionados.

    Esta função é usada no processamento em lote: as checkboxes marcadas no
    PDF de referência definem quais tipos de documento devem ser extraídos nos
    demais PDFs da pasta.
    """
    wanted = {title for title in titles if title}
    if not wanted:
        return []
    return [marker for marker in markers if marker.title in wanted]


def unique_pages(markers: Iterable[Marker]) -> list[int]:
    pages: set[int] = set()
    for marker in markers:
        pages.update(marker.pages)
    return sorted(pages)


def _write_pdf(writer: PdfWriter, target: Path, replace: bool) -> Path:
    """Grava por completo antes de publicar. Nomes automáticos nunca sobrescrevem."""
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=target.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            writer.write(stream)
        output = target
        if not replace:
            suffix = 2
            while True:
                try:
                    output.touch(exist_ok=False)
                    break
                except FileExistsError:
                    output = target.with_name(f"{target.stem} ({suffix}){target.suffix}")
                    suffix += 1
        try:
            temporary.replace(output)
        except OSError:
            if not replace:
                output.unlink(missing_ok=True)
            raise
        return output
    finally:
        temporary.unlink(missing_ok=True)


def save_pages_as_pdf(
    original_pdf: str | os.PathLike[str],
    page_indices: Iterable[int],
    output_path: str | os.PathLike[str],
    markers_to_add: Iterable[Marker] = (),
    *,
    replace: bool = False,
    cancelled: Callable[[], bool] | None = None,
) -> Path:
    """Salva páginas selecionadas e recria bookmarks que ainda apontam para elas."""
    out = Path(output_path)
    if replace and out.exists() and out.samefile(original_pdf):
        raise ValueError("Escolha um destino diferente do PDF original.")
    reader = PdfReader(str(original_pdf))
    writer = PdfWriter()
    selected = sorted({int(p) for p in page_indices if 0 <= int(p) < len(reader.pages)})
    if not selected:
        raise ValueError("Nenhuma página válida foi selecionada.")

    page_map: dict[int, int] = {}
    for new_index, old_index in enumerate(selected):
        if cancelled and cancelled():
            raise InterruptedError("Operação cancelada.")
        writer.add_page(reader.pages[old_index])
        page_map[old_index] = new_index

    try:
        if reader.metadata:
            metadata = {k: str(v) for k, v in reader.metadata.items() if v is not None}
            if metadata:
                writer.add_metadata(metadata)
    except Exception:
        pass

    # Adiciona somente bookmarks cuja página inicial foi realmente exportada.
    seen: set[tuple[str, int]] = set()
    for marker in sorted(markers_to_add, key=lambda m: (m.start_page, m.depth, m.title)):
        if marker.start_page not in page_map:
            continue
        key = (marker.title, marker.start_page)
        if key in seen:
            continue
        seen.add(key)
        try:
            writer.add_outline_item(marker.title, page_map[marker.start_page])
        except Exception:
            # Falha em bookmark não deve invalidar o PDF exportado.
            pass

    if cancelled and cancelled():
        raise InterruptedError("Operação cancelada.")
    return _write_pdf(writer, out, replace)


def extract_text_from_pages(
    pdf_path: str | os.PathLike[str],
    page_indices: Iterable[int],
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> str:
    reader = PdfReader(str(pdf_path))
    pages = sorted({int(p) for p in page_indices if 0 <= int(p) < len(reader.pages)})
    chunks: list[str] = []
    total = len(pages)
    for pos, page_index in enumerate(pages, 1):
        if cancelled and cancelled():
            raise InterruptedError("Operação cancelada.")
        if progress:
            progress(pos, total, f"Extraindo texto da página {page_index + 1} de {len(reader.pages)}...")
        text = reader.pages[page_index].extract_text() or ""
        chunks.append(f"--- Página {page_index + 1} ---\n{text.strip()}".rstrip())
    return "\n\n".join(chunks).strip()


def find_text_page(
    pdf_path: str | os.PathLike[str],
    query: str,
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> int | None:
    reader = PdfReader(str(pdf_path))
    needle = query.casefold()
    total = len(reader.pages)
    for index, page in enumerate(reader.pages):
        if cancelled and cancelled():
            raise InterruptedError("Operação cancelada.")
        if progress:
            progress(index + 1, total, f"Analisando página {index + 1} de {total}...")
        try:
            text = (page.extract_text() or "").casefold()
        except Exception:
            text = ""
        if needle in text:
            return index
    return None


def split_pdf(
    input_path: str | os.PathLike[str],
    output_dir: str | os.PathLike[str],
    chunk_size: int,
    progress: ProgressCallback | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> list[Path]:
    if chunk_size <= 0:
        raise ValueError("O número de páginas deve ser maior que zero.")
    reader = PdfReader(str(input_path))
    total_pages = len(reader.pages)
    base = Path(input_path).stem
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs: list[Path] = []
    total_parts = math.ceil(total_pages / chunk_size) if total_pages else 0

    for part, start in enumerate(range(0, total_pages, chunk_size), 1):
        if cancelled and cancelled():
            raise InterruptedError("Operação cancelada.")
        end = min(start + chunk_size, total_pages)
        if progress:
            progress(part, total_parts, f"Criando parte {part} de {total_parts}...")
        writer = PdfWriter()
        for page_index in range(start, end):
            writer.add_page(reader.pages[page_index])
        output = out_dir / f"{base}_parte_{part}.pdf"
        outputs.append(_write_pdf(writer, output, replace=False))
    return outputs


def sanitize_filename(title: str, max_length: int = 120) -> str:
    title = re.sub(r"[\\/:*?\"<>|]+", "_", title)
    title = re.sub(r"\s+", " ", title).strip(" ._")
    title = re.sub(r"[\x00-\x1f]", "_", title)
    title = title[:max_length].rstrip(" ._") or "documento"
    if re.fullmatch(r"CON|PRN|AUX|NUL|(?:COM|LPT)[1-9¹²³]", title.split(".")[0].rstrip(), re.I):
        title = "_" + title
    # Muitos sistemas de arquivos Linux limitam cada componente a 255 bytes.
    return title.encode("utf-8")[:240].decode("utf-8", errors="ignore").rstrip(" ._") or "documento"


def format_size(size_bytes: float) -> str:
    if size_bytes <= 0:
        return "0 KB"
    units = ["B", "KB", "MB", "GB", "TB"]
    power = min(int(math.floor(math.log(size_bytes, 1024))), len(units) - 1)
    value = size_bytes / (1024**power)
    if power == 0:
        return f"{int(value)} {units[power]}"
    return f"{value:.1f} {units[power]}"
