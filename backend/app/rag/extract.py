"""Page-by-page PDF text extraction using pypdf."""

from pathlib import Path
from pypdf import PdfReader
from pypdf.errors import PdfReadError


class PdfExtractionError(Exception):
    """Raised when a PDF is encrypted, corrupt, or has no extractable text."""


def extract_pdf_pages(file_path: Path, min_total_chars: int = 50) -> list[dict]:
    """Extract text page by page, preserving 1-based page numbers."""
    try:
        reader = PdfReader(str(file_path))
    except (PdfReadError, OSError, ValueError) as exc:
        raise PdfExtractionError("Corrupt or unreadable PDF file.") from exc
    except Exception as exc:
        raise PdfExtractionError("Corrupt or unreadable PDF file.") from exc

    if reader.is_encrypted:
        raise PdfExtractionError("Encrypted PDFs are not supported.")

    pages: list[dict] = []
    total_chars = 0

    try:
        for idx, page in enumerate(reader.pages, start=1):
            raw_text = page.extract_text() or ""
            total_chars += len(raw_text.strip())
            pages.append({"page": idx, "text": raw_text})
    except Exception as exc:
        raise PdfExtractionError("Corrupt or unreadable PDF file.") from exc

    if not pages or total_chars < min_total_chars:
        raise PdfExtractionError("scanned PDF, no extractable text")

    return pages
