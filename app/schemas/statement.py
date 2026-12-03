from datetime import datetime
from uuid import UUID

from pydantic import BaseModel

from app.models.statement import StatementStatus


class StatementOut(BaseModel):
    id: UUID
    bank_name: str
    status: StatementStatus
    error_code: str | None
    failure_reason: str | None
    attempt_count: int
    transaction_count: int | None
    uploaded_at: datetime
    last_attempt_at: datetime | None

    model_config = {"from_attributes": True}