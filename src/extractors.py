"""Enterprise-grade multi-format document extractors with security guards and fallback mechanisms.

Supports:
- TXT: Multi-encoding safe reading (UTF-8, UTF-16, Latin-1 fallback).
- DOCX: Paragraphs, ordered lists, and structured multi-column tables.
- PDF: Page-level extraction with stream safety and optional OCR fallback.
"""

from __future__ import annotations

import io
import logging
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Type

from .security import SecurityError, SecurityGuard

logger = logging.getLogger(__name__)


class ExtractionError(Exception):
    """Raised when an extractor fails to parse a document."""
    pass


class BaseExtractor(ABC):
    """Abstract base class for document format extractors."""

    @abstractmethod
    def extract(self, path: Path) -> str:
        """Extract text from the specified file path."""
        pass


class TxtExtractor(BaseExtractor):
    """Extracts text from plain text files with robust encoding fallback."""

    def extract(self, path: Path) -> str:
        encodings = ["utf-8", "utf-8-sig", "latin-1", "cp1252"]
        for enc in encodings:
            try:
                return path.read_text(encoding=enc)
            except UnicodeDecodeError:
                continue
        # Fallback with replacement
        return path.read_text(encoding="utf-8", errors="replace")


class DocxExtractor(BaseExtractor):
    """Extracts structured text from Microsoft Word documents (.docx) including tables."""

    def extract(self, path: Path) -> str:
        try:
            from docx import Document
        except ImportError as exc:
            raise ExtractionError("python-docx is required to extract DOCX files.") from exc

        try:
            doc = Document(str(path))
            chunks: list[str] = []
            
            # Extract main paragraphs
            for p in doc.paragraphs:
                text = p.text.strip()
                if text:
                    chunks.append(text)
            
            # Extract structured table cells
            for table in doc.tables:
                for row in table.rows:
                    row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if row_cells:
                        # Deduplicate adjacent identical cells from merged columns
                        deduped = []
                        for cell_text in row_cells:
                            if not deduped or deduped[-1] != cell_text:
                                deduped.append(cell_text)
                        chunks.append(" | ".join(deduped))

            return "\n".join(chunks)
        except Exception as exc:
            raise ExtractionError(f"Failed to extract DOCX '{path.name}': {exc}") from exc


class PdfExtractor(BaseExtractor):
    """Extracts text from PDF documents with page boundaries and OCR fallback."""

    def extract(self, path: Path) -> str:
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise ExtractionError("pypdf is required to extract PDF files.") from exc

        try:
            reader = PdfReader(str(path))
            extracted_pages: list[str] = []
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    extracted_pages.append(page_text.strip())

            full_text = "\n\n".join(extracted_pages).strip()
            if full_text:
                return full_text

            # If no text extracted, attempt OCR fallback
            return self._attempt_ocr(path)
        except ExtractionError:
            raise
        except Exception as exc:
            raise ExtractionError(f"Failed to read PDF '{path.name}': {exc}") from exc

    def _attempt_ocr(self, path: Path) -> str:
        """Attempt local OCR using PyMuPDF and Tesseract if installed."""
        try:
            import fitz  # PyMuPDF
            import pytesseract
            from PIL import Image

            doc = fitz.open(str(path))
            pages = []
            for page in doc:
                pix = page.get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                text = pytesseract.image_to_string(img)
                if text.strip():
                    pages.append(text.strip())
            doc.close()
            result = "\n\n".join(pages).strip()
            if not result:
                raise ExtractionError(f"Scanned PDF '{path.name}' contained no extractable OCR text.")
            return result
        except ImportError:
            raise ExtractionError(
                f"PDF '{path.name}' appears to be a scanned image. "
                "Install 'pymupdf', 'pytesseract', and the Tesseract binary for OCR support."
            )


# Registry of extractors
EXTRACTOR_REGISTRY: Dict[str, Type[BaseExtractor]] = {
    ".txt": TxtExtractor,
    ".docx": DocxExtractor,
    ".pdf": PdfExtractor,
}


def extract_text(path: str | Path, max_file_bytes: int = 15 * 1024 * 1024) -> str:
    """Safely extract text from TXT, DOCX, or PDF files with security validation.
    
    Args:
        path: File path to the document.
        max_file_bytes: Maximum allowed file size in bytes (default 15MB).
    
    Returns:
        Sanitized extracted text string.
        
    Raises:
        FileNotFoundError: If the file does not exist.
        SecurityError: If file exceeds size limits.
        ValueError: If file extension is unsupported.
        ExtractionError: If text extraction fails.
    """
    path_obj = Path(path)
    SecurityGuard.validate_file_size(path_obj, max_bytes=max_file_bytes)

    suffix = path_obj.suffix.lower()
    extractor_cls = EXTRACTOR_REGISTRY.get(suffix)
    if not extractor_cls:
        supported = ", ".join(EXTRACTOR_REGISTRY.keys())
        raise ValueError(f"Unsupported file format '{suffix}'. Supported formats: {supported}")

    raw_text = extractor_cls().extract(path_obj)
    return SecurityGuard.sanitize_text(raw_text)
