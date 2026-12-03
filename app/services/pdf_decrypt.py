"""
Decrypts a password-protected PDF entirely in memory.

The password is used once, here. It is never written to disk, never logged,
and never stored on the statements row.
"""

import io

import pikepdf

from app.services.statement_errors import CorruptPDFError, WrongPasswordError


def decrypt_pdf_bytes(file_bytes: bytes, password: str) -> bytes:
    try:
        with pikepdf.open(io.BytesIO(file_bytes), password=password) as pdf:
            output_buffer = io.BytesIO()
            pdf.save(output_buffer)
            return output_buffer.getvalue()
    except pikepdf.PasswordError:
        raise WrongPasswordError("Incorrect password for this PDF.")
    except pikepdf.PdfError as e:
        raise CorruptPDFError(
            "Could not open the PDF. It may be corrupt or not a valid PDF."
        ) from e