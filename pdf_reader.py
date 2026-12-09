"""PDF discovery and text extraction helpers."""

from pathlib import Path

import pdfplumber


class PDFProcessingError(Exception):
    """Raised when a PDF cannot be read or contains no extractable text."""


def find_pdf_files(folder):
    """Return all PDF files under a folder, including nested directories."""
    folder = Path(folder)
    if not folder.is_dir():
        return []
    return sorted(
        (path for path in folder.rglob("*") if path.is_file() and path.suffix.lower() == ".pdf"),
        key=lambda path: str(path).lower(),
    )


def extract_pdf_text(pdf_path):
    """Extract text from every page and return the text and page count."""
    pdf_path = Path(pdf_path)
    if not pdf_path.is_file():
        raise PDFProcessingError(f"PDF file not found: {pdf_path}")

    try:
        with pdfplumber.open(pdf_path) as pdf:
            page_count = len(pdf.pages)
            if page_count == 0:
                raise PDFProcessingError("The PDF contains no pages.")

            page_text = [page.extract_text() or "" for page in pdf.pages]
    except PDFProcessingError:
        raise
    except Exception as error:
        raise PDFProcessingError(
            f"Could not read {pdf_path.name}: {error}"
        ) from error

    text = "\n".join(page_text).strip()
    if not text:
        raise PDFProcessingError(
            "No selectable text was found. The PDF may be scanned; OCR is not "
            "included in this project."
        )
    return text, page_count
