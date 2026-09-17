from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class Marker:
    """Um marcador (bookmark) do PDF e o intervalo de páginas que ele representa."""

    title: str
    start_page: int  # zero-based, inclusivo
    end_page: int  # zero-based, inclusivo
    depth: int = 0

    @property
    def pages(self) -> list[int]:
        return list(range(self.start_page, self.end_page + 1))

    @property
    def page_range_text(self) -> str:
        start = self.start_page + 1
        end = self.end_page + 1
        return f"p. {start}" if start == end else f"p. {start}-{end}"

    @property
    def display_text(self) -> str:
        return f"{self.title} ({self.page_range_text})"
