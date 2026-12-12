"""The student's saved opportunities (shortlist)."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Opportunity, SavedOpportunity, User
from backend.recommendations import opportunity_out
from backend.routers.common import find_opportunity, find_saved
from backend.schemas import OpportunityOut

router = APIRouter(prefix="/api/saved", tags=["saved"])


@router.get("", response_model=list[OpportunityOut])
def list_saved(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = (select(Opportunity).join(SavedOpportunity)
             .where(SavedOpportunity.user_id == user.id)
             .order_by(SavedOpportunity.created_at.desc()))
    return [opportunity_out(row, saved=True) for row in db.scalars(query)]


@router.post("/{opportunity_id}", status_code=201)
def save(opportunity_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    find_opportunity(db, opportunity_id)
    if find_saved(db, user.id, opportunity_id) is None:
        db.add(SavedOpportunity(user_id=user.id, opportunity_id=opportunity_id))
        db.commit()
    return {"saved": True}


@router.delete("/{opportunity_id}", status_code=204)
def unsave(opportunity_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    find_opportunity(db, opportunity_id)
    existing = find_saved(db, user.id, opportunity_id)
    if existing is not None:
        db.delete(existing)
        db.commit()

