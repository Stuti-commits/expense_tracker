"""statement retry fields + extra indexes

Revision ID: 0004_statement_retry_and_indexes
Revises: 0003_goal_contributions
Create Date: 2026-12-03

NOTE: ix_transactions_user_date (user_id, date) already exists from 0001,
so it is NOT created again here.
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_statement_retry_and_indexes"
down_revision = "0003_goal_contributions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- statements: retry / status flow ---
    op.add_column("statements", sa.Column("error_code", sa.String(), nullable=True))
    op.add_column(
        "statements",
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column("statements", sa.Column("transaction_count", sa.Integer(), nullable=True))
    op.add_column(
        "statements",
        sa.Column("last_attempt_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    # Backfill rows that existed before this migration.
    op.execute("UPDATE statements SET last_attempt_at = uploaded_at")
    op.execute(
        """
        UPDATE statements s
        SET transaction_count = (SELECT COUNT(*) FROM transactions t WHERE t.statement_id = s.id)
        WHERE s.status = 'parsed'
        """
    )

    # --- indexes ---
    # Dashboard queries filter user_id + direction + a date range.
    op.create_index(
        "ix_transactions_user_direction_date", "transactions", ["user_id", "direction", "date"]
    )
    # Speeds up ON DELETE CASCADE from statements and per-statement lookups.
    op.create_index("ix_transactions_statement_id", "transactions", ["statement_id"])
    op.create_index("ix_statements_user_status", "statements", ["user_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_statements_user_status", table_name="statements")
    op.drop_index("ix_transactions_statement_id", table_name="transactions")
    op.drop_index("ix_transactions_user_direction_date", table_name="transactions")
    op.drop_column("statements", "last_attempt_at")
    op.drop_column("statements", "transaction_count")
    op.drop_column("statements", "attempt_count")
    op.drop_column("statements", "error_code")