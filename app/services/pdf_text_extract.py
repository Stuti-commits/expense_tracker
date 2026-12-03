"""
Extracts raw text from a decrypted PDF, in memory.

Raises a typed error instead of returning garbage: a PDF that can't be read
is CorruptPDFError, and a PDF with no selectable text (a scanned image)
is NoTextFoundError.
"""

import io

import pdfplumber

from app.services.statement_errors import CorruptPDFError, NoTextFoundError


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            pages_text = [(page.extract_text() or "") for page in pdf.pages]
    except Exception as e:
        raise CorruptPDFError("Could not read text from this PDF.") from e

    if not any(p.strip() for p in pages_text):
        raise NoTextFoundError()

    return "\n--- PAGE BREAK ---\n".join(pages_text)