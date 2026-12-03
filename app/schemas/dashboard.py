from pydantic import BaseModel
from decimal import Decimal
from datetime import date
from uuid import UUID

from app.models.transaction import TransactionTier, TransactionCategory
from app.models.goal import GoalType, GoalStatus


class TierBreakdownItem(BaseModel):
    tier: TransactionTier
    total: Decimal
    transaction_count: int


class CategoryBreakdownItem(BaseModel):
    category: TransactionCategory
    total: Decimal
    transaction_count: int


class GoalProgressItem(BaseModel):
    goal_id: UUID
    type: GoalType
    status: GoalStatus
    target_amount: Decimal
    current_amount: Decimal
    percentage: float
    start_date: date
    end_date: date
    days_remaining: int


class ContributorBreakdownItem(BaseModel):
    user_id: str
    email: str | None
    total_contributed: Decimal


class PartnershipComparisonOut(BaseModel):
    goal_id: UUID
    target_amount: Decimal
    current_amount: Decimal
    contributors: list[ContributorBreakdownItem]