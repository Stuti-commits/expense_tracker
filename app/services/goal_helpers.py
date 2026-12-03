from datetime import date
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.goal import Goal, GoalType, GoalStatus
from app.models.partnership import Partnership, PartnershipStatus


def sync_goal_expiry(db: Session, goal: Goal, partnership: Partnership | None) -> None:
    if goal.status == GoalStatus.active and goal.end_date < date.today():
        goal.status = (
            GoalStatus.completed if goal.current_amount >= goal.target_amount else GoalStatus.missed
        )
        if partnership is not None and partnership.status == PartnershipStatus.active:
            partnership.status = PartnershipStatus.completed
        db.commit()


def maybe_complete_on_target_reached(db: Session, goal: Goal, partnership: Partnership | None) -> None:
    if goal.status == GoalStatus.active and goal.current_amount >= goal.target_amount:
        goal.status = GoalStatus.completed
        if partnership is not None and partnership.status == PartnershipStatus.active:
            partnership.status = PartnershipStatus.completed
        db.commit()


def get_partnership_for_goal(db: Session, goal_id: UUID) -> Partnership | None:
    return db.query(Partnership).filter(Partnership.goal_id == goal_id).first()


def get_goal_with_auth(db: Session, goal_id: UUID, user_uid: str) -> tuple[Goal, Partnership | None]:
    goal = db.query(Goal).filter(Goal.id == goal_id).first()
    if goal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")

    partnership = get_partnership_for_goal(db, goal.id) if goal.type == GoalType.partnership else None

    authorized = goal.user_id == user_uid
    if partnership is not None:
        authorized = authorized or (
            partnership.user_b_id == user_uid and partnership.status == PartnershipStatus.active
        )

    if not authorized:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Goal not found.")

    sync_goal_expiry(db, goal, partnership)
    return goal, partnership