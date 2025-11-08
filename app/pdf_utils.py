from __future__ import annotations

from pathlib import Path

from pypdf import PdfReader


def load_pdf_text(file_path: str) -> str:
    """Extract plain text from a PDF statement."""

    reader = PdfReader(file_path)
    text_chunks: list[str] = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        text_chunks.append(page_text)
    return "\n".join(text_chunks)
