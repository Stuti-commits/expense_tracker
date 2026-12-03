import uuid

from sqlalchemy import Column, String, Numeric, DateTime, ForeignKey, func
from sqlalchemy.dialects.postgresql import UUID

from app.db.database import Base


class GoalContribution(Base):
    """
    One row per contribution toward a goal. This is what makes partnership
    contribution comparison possible -- goals.current_amount is just a
    running total and does NOT tell you which partner contributed how much.
    This table is the actual ledger underneath it.
    """

    __tablename__ = "goal_contributions"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    goal_id = Column(
        UUID(as_uuid=True), ForeignKey("goals.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id = Column(String, nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    contributed_at = Column(DateTime(timezone=True), server_default=func.now())     