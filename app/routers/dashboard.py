from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, CurrentUser
from app.db.database import get_db
from app.models.transaction import Transaction, TransactionDirection, TransactionTier
from app.models.goal import Goal, GoalType
from app.models.partnership import Partnership
from app.models.goal_contribution import GoalContribution
from app.models.user import User
from app.schemas.dashboard import (
    TierBreakdownItem,
    CategoryBreakdownItem,
    GoalProgressItem,
    PartnershipComparisonOut,
    ContributorBreakdownItem,
)
from app.services.goal_helpers import sync_goal_expiry, get_partnership_for_goal, get_goal_with_auth

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/spend-by-tier", response_model=list[TierBreakdownItem])
def spend_by_tier(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(
        Transaction.tier,
        func.sum(Transaction.amount).label("total"),
        func.count(Transaction.id).label("count"),
    ).filter(
        Transaction.user_id == user.uid,
        Transaction.direction == TransactionDirection.debit,
    )
    if start_date is not None:
        query = query.filter(Transaction.date >= start_date)
    if end_date is not None:
        query = query.filter(Transaction.date <= end_date)

    rows = query.group_by(Transaction.tier).all()
    return [
        TierBreakdownItem(tier=row.tier, total=row.total, transaction_count=row.count) for row in rows
    ]


@router.get("/spend-by-category", response_model=list[CategoryBreakdownItem])
def spend_by_category(
    start_date: date | None = Query(None),
    end_date: date | None = Query(None),
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = db.query(
        Transaction.category,
        func.sum(Transaction.amount).label("total"),
        func.count(Transaction.id).label("count"),
    ).filter(
        Transaction.user_id == user.uid,
        Transaction.direction == TransactionDirection.debit,
    )
    if start_date is not None:
        query = query.filter(Transaction.date >= start_date)
    if end_date is not None:
        query = query.filter(Transaction.date <= end_date)

    rows = query.group_by(Transaction.category).all()
    return [
        CategoryBreakdownItem(category=row.category, total=row.total, transaction_count=row.count)
        for row in rows
    ]


@router.get("/goals-progress", response_model=list[GoalProgressItem])
def goals_progress(
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    own_goals = db.query(Goal).filter(Goal.user_id == user.uid).all()
    partner_goal_ids = [
        p.goal_id
        for p in db.query(Partnership)
        .filter(Partnership.user_b_id == user.uid)
        .filter(Partnership.status == "active")
        .all()
    ]
    partner_goals = db.query(Goal).filter(Goal.id.in_(partner_goal_ids)).all() if partner_goal_ids else []
    all_goals = own_goals + partner_goals

    result = []
    today = date.today()
    for g in all_goals:
        partnership = get_partnership_for_goal(db, g.id) if g.type == GoalType.partnership else None
        sync_goal_expiry(db, g, partnership)

        percentage = float(g.current_amount) / float(g.target_amount) * 100 if g.target_amount else 0.0
        percentage = min(percentage, 100.0)

        result.append(
            GoalProgressItem(
                goal_id=g.id,
                type=g.type,
                status=g.status,
                target_amount=g.target_amount,
                current_amount=g.current_amount,
                percentage=round(percentage, 1),
                start_date=g.start_date,
                end_date=g.end_date,
                days_remaining=(g.end_date - today).days,
            )
        )
    return result


@router.get("/partnership-comparison/{goal_id}", response_model=PartnershipComparisonOut)
def partnership_comparison(
    goal_id: UUID,
    user: CurrentUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    goal, partnership = get_goal_with_auth(db, goal_id, user.uid)

    if goal.type != GoalType.partnership:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This endpoint is only for partnership goals.",
        )

    rows = (
        db.query(
            GoalContribution.user_id,
            func.sum(GoalContribution.amount).label("total"),
        )
        .filter(GoalContribution.goal_id == goal.id)
        .group_by(GoalContribution.user_id)
        .all()
    )

    contributors = []
    for row in rows:
        user_row = db.query(User).filter(User.id == row.user_id).first()
        contributors.append(
            ContributorBreakdownItem(
                user_id=row.user_id,
                email=user_row.email if user_row else None,
                total_contributed=row.total,
            )
        )

    return PartnershipComparisonOut(
        goal_id=goal.id,
        target_amount=goal.target_amount,
        current_amount=goal.current_amount,
        contributors=contributors,
    )