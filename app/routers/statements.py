import hashlib
import logging
from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, CurrentUser
from app.db.database import get_db
from app.models.statement import Statement, StatementStatus
from app.models.transaction import Transaction, TransactionDirection
from app.models.user import User
from app.schemas.statement import StatementOut
from app.services.classification import classify_transaction
from app.services.merchant_normalize import normalize_merchant
from app.services.parsers.registry import get_parser
from app.services.pdf_decrypt import decrypt_pdf_bytes
from app.services.pdf_text_extract import extract_text_from_pdf
from app.services.statement_errors import (
    StatementError,
    EmptyFileError,
    FileTooLargeError,
    NotAPDFError,
    UnsupportedBankError,
    NoTransactionsFoundError,
)
from app.services.tx_hash import compute_tx_hash

router = APIRouter(prefix="/statements", tags=["statements"])

# Never log the password or the file contents here -- only ids and codes.
logger = logging.getLogger("app.statements")

MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

# A statement stuck in "processing" longer than this is assumed to be a
# crashed run (server restarted mid-parse), so it may be retried.
STALE_PROCESSING_AFTER = timedelta(minutes=10)


def _http_error(e: StatementError) -> HTTPException:
    return HTTPException(
        status_code=e.http_status,
        detail={"error_code": e.code, "message": e.user_message},
    )


def _conflict(message: str, statement_id: UUID | None = None) -> HTTPException:
    detail = {"error_code": "already_uploaded", "message": message}
    if statement_id is not None:
        detail["statement_id"] = str(statement_id)
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)


async def _read_pdf_upload(file: UploadFile) -> bytes:
    # Read at most limit+1 bytes so an oversized upload is rejected
    # without loading the whole thing into memory.
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise EmptyFileError()
    if len(data) > MAX_UPLOAD_BYTES:
        raise FileTooLargeError()
    if b"%PDF-" not in data[:1024]:
        raise NotAPDFError()
    return data


def _claim_statement(db: Session, user_id: str, bank_name: str, file_hash: str) -> Statement:
    """
    Decides whether this upload may proceed, and marks the row `processing`.

      - no row yet            -> create one (attempt 1)
      - row is `parsed`       -> 409, already done
      - row is `processing`   -> 409, unless it is stale (crashed run)
      - row is `failed`       -> RETRY: reuse the same row, attempt_count + 1

    The retry is one conditional UPDATE, so two simultaneous retries can't
    both win: only the request that changes a row gets to proceed.
    """
    existing = (
        db.query(Statement)
        .filter(Statement.user_id == user_id, Statement.file_hash == file_hash)
        .first()
    )

    if existing is None:
        statement = Statement(
            user_id=user_id,
            bank_name=bank_name,
            file_hash=file_hash,
            status=StatementStatus.processing,
            attempt_count=1,
        )
        db.add(statement)
        try:
            db.commit()
        except IntegrityError:
            # Another request inserted the same (user, file) a moment ago.
            db.rollback()
            raise _conflict("This file is already being processed.")
        db.refresh(statement)
        return statement

    if existing.status == StatementStatus.parsed:
        raise _conflict("This exact file was already uploaded and parsed.", existing.id)

    cutoff = datetime.now(timezone.utc) - STALE_PROCESSING_AFTER
    claimed = (
        db.query(Statement)
        .filter(
            Statement.id == existing.id,
            or_(
                Statement.status == StatementStatus.failed,
                and_(
                    Statement.status == StatementStatus.processing,
                    Statement.last_attempt_at < cutoff,
                ),
            ),
        )
        .update(
            {
                Statement.status: StatementStatus.processing,
                Statement.bank_name: bank_name,
                Statement.attempt_count: Statement.attempt_count + 1,
                Statement.error_code: None,
                Statement.failure_reason: None,
                Statement.last_attempt_at: func.now(),
            },
            synchronize_session=False,
        )
    )
    db.commit()

    if claimed == 0:
        raise _conflict(
            "This file is still being processed. Try again in a few minutes.",
            existing.id,
        )

    db.refresh(existing)
    return existing


def _mark_failed(db: Session, statement_id: UUID, error_code: str, reason: str) -> None:
    db.query(Statement).filter(Statement.id == statement_id).update(
        {
            Statement.status: StatementStatus.failed,
            Statement.error_code: error_code,
            Statement.failure_reason: reason[:500],
        },
        synchronize_session=False,
    )
    db.commit()


@router.post("/upload")
async def upload_statement(
    bank_name: str = Form(...),
    password: str = Form(...),
    debug_raw_text: bool = Form(False),
    file: UploadFile = File(...),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Upload an encrypted bank statement PDF: decrypt in memory, extract text,
    parse, normalize, classify, and insert (skipping duplicates).

    RETRY: if an earlier attempt for the same file `failed`, upload the same
    file again. The same statements row is reused and attempt_count goes up.
    A retry means re-uploading because the server never stores your
    password or your PDF.

    debug_raw_text=true: decrypt + extract only. No database writes at all.
    """
    # --- 1. Cheap checks first: nothing touches the database yet ---------
    try:
        file_bytes = await _read_pdf_upload(file)
    except StatementError as e:
        raise _http_error(e)

    if debug_raw_text:
        try:
            raw_text = extract_text_from_pdf(decrypt_pdf_bytes(file_bytes, password))
        except StatementError as e:
            raise _http_error(e)
        return {
            "mode": "debug_raw_text",
            "note": "No database row was created for this preview.",
            "raw_text": raw_text,
        }

    try:
        parser_fn = get_parser(bank_name)
    except ValueError as e:
        raise _http_error(UnsupportedBankError(str(e)))

    user_row = db.query(User).filter(User.id == user.uid).first()
    if user_row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error_code": "user_not_found",
                "message": "User not found. Call POST /users/sync first.",
            },
        )

    # --- 2. Claim the statement row (new upload or retry) ----------------
    file_hash = hashlib.sha256(file_bytes).hexdigest()
    statement = _claim_statement(db, user.uid, bank_name, file_hash)
    statement_id = statement.id
    attempt = statement.attempt_count

    # --- 3. Process. Any failure is recorded on the row, never lost -------
    try:
        decrypted_bytes = decrypt_pdf_bytes(file_bytes, password)
        raw_text = extract_text_from_pdf(decrypted_bytes)

        parsed_lines = parser_fn(raw_text)
        if not parsed_lines:
            raise NoTransactionsFoundError()

        prepared = []
        for line in parsed_lines:
            prepared.append(
                (
                    line,
                    normalize_merchant(bank_name, line.narration_raw),
                    compute_tx_hash(
                        user_id=user.uid,
                        tx_date=line.date,
                        amount=line.amount,
                        direction=line.direction.value,
                        merchant_raw=line.narration_raw,
                    ),
                )
            )

        # One query for all hashes, instead of one query per transaction.
        existing_hashes = {
            h
            for (h,) in db.query(Transaction.tx_hash)
            .filter(Transaction.tx_hash.in_([p[2] for p in prepared]))
            .all()
        }

        inserted = []
        skipped_duplicates = []
        seen_in_file = set()

        for line, merchant_normalized, tx_hash in prepared:
            if tx_hash in existing_hashes or tx_hash in seen_in_file:
                skipped_duplicates.append(
                    {
                        "date": line.date.isoformat(),
                        "amount": str(line.amount),
                        "merchant_raw": line.narration_raw,
                        "reason": "Duplicate of an existing transaction",
                    }
                )
                continue
            seen_in_file.add(tx_hash)

            tx_direction = TransactionDirection(line.direction.value)
            category, tier = classify_transaction(
                db, user_row, merchant_normalized, line.amount, tx_direction
            )
            tx = Transaction(
                statement_id=statement_id,
                user_id=user.uid,
                date=line.date,
                amount=line.amount,
                direction=tx_direction,
                merchant_raw=line.narration_raw,
                merchant_normalized=merchant_normalized,
                category=category,
                tier=tier,
                is_manual_override=False,
                tx_hash=tx_hash,
            )
            db.add(tx)
            inserted.append(tx)

        # flush assigns ids, so the response can be built before the commit.
        db.flush()
        transactions_out = [
            {
                "id": str(tx.id),
                "date": tx.date.isoformat(),
                "merchant_raw": tx.merchant_raw,
                "merchant_normalized": tx.merchant_normalized,
                "amount": str(tx.amount),
                "direction": tx.direction.value,
                "category": tx.category.value,
                "tier": tx.tier.value,
            }
            for tx in inserted
        ]

        # Transactions and the `parsed` status commit together: all or nothing.
        statement.status = StatementStatus.parsed
        statement.transaction_count = (
            db.query(func.count(Transaction.id))
            .filter(Transaction.statement_id == statement_id)
            .scalar()
        )
        statement.error_code = None
        statement.failure_reason = None
        db.commit()

        logger.info(
            "statement_parsed id=%s attempt=%s inserted=%s skipped=%s",
            statement_id, attempt, len(inserted), len(skipped_duplicates),
        )
        return {
            "statement_id": str(statement_id),
            "status": "parsed",
            "attempt_count": attempt,
            "inserted_count": len(inserted),
            "skipped_duplicate_count": len(skipped_duplicates),
            "transactions": transactions_out,
            "skipped_duplicates": skipped_duplicates,
        }

    except StatementError as e:
        db.rollback()
        _mark_failed(db, statement_id, e.code, e.user_message)
        logger.warning(
            "statement_failed id=%s attempt=%s code=%s", statement_id, attempt, e.code
        )
        raise _http_error(e)

    except IntegrityError:
        # A parallel upload inserted the same transactions first.
        db.rollback()
        _mark_failed(
            db, statement_id, "concurrent_duplicate",
            "Another upload inserted the same transactions at the same time.",
        )
        logger.warning("statement_failed id=%s code=concurrent_duplicate", statement_id)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "error_code": "concurrent_duplicate",
                "message": "These transactions were added by another upload. Try again.",
            },
        )

    except Exception:
        db.rollback()
        # logger.exception prints the traceback (not variable values), so
        # the password in this function's locals is not written to the log.
        logger.exception("statement_unexpected_error id=%s attempt=%s", statement_id, attempt)
        _mark_failed(db, statement_id, "unexpected_error", "Unexpected error while processing.")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={
                "error_code": "unexpected_error",
                "message": "Unexpected error while processing statement.",
            },
        )


@router.get("", response_model=list[StatementOut])
def list_statements(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """All your statements with status, error_code and attempt_count."""
    return (
        db.query(Statement)
        .filter(Statement.user_id == user.uid)
        .order_by(Statement.uploaded_at.desc())
        .all()
    )


@router.get("/{statement_id}", response_model=StatementOut)
def get_statement(
    statement_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    statement = (
        db.query(Statement)
        .filter(Statement.id == statement_id, Statement.user_id == user.uid)
        .first()
    )
    if statement is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Statement not found.")
    return statement