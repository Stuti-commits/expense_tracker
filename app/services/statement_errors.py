"""
Typed errors for the statement-processing pipeline.

Services raise these. The router turns each one into:
  (a) a clean HTTP response for the user, and
  (b) a short error_code saved on the statements row, so a failed
      statement tells you WHY it failed without reading server logs.
"""


class StatementError(Exception):
    code = "unexpected_error"
    http_status = 500
    default_message = "Something went wrong while processing this statement."

    def __init__(self, message: str | None = None):
        self.user_message = message or self.default_message
        super().__init__(self.user_message)


class EmptyFileError(StatementError):
    code = "empty_file"
    http_status = 400
    default_message = "Empty file uploaded."


class FileTooLargeError(StatementError):
    code = "file_too_large"
    http_status = 413
    default_message = "File is too large. The limit is 10 MB."


class NotAPDFError(StatementError):
    code = "not_a_pdf"
    http_status = 400
    default_message = "The uploaded file is not a PDF."


class UnsupportedBankError(StatementError):
    code = "unsupported_bank"
    http_status = 400
    default_message = "This bank is not supported yet."


class WrongPasswordError(StatementError):
    code = "wrong_password"
    http_status = 422
    default_message = "Incorrect password for this PDF."


class CorruptPDFError(StatementError):
    code = "corrupt_pdf"
    http_status = 422
    default_message = "Could not read this PDF. It may be corrupt."


class NoTextFoundError(StatementError):
    code = "no_text_found"
    http_status = 422
    default_message = (
        "No readable text found in this PDF. It may be a scanned image, "
        "which needs OCR (not supported yet)."
    )


class NoTransactionsFoundError(StatementError):
    code = "no_transactions_found"
    http_status = 422
    default_message = (
        "No transactions could be read from this statement. The layout may "
        "not match the parser for this bank."
    )