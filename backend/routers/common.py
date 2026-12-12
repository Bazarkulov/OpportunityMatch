"""Helpers shared by several routers."""
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.models import Opportunity, SavedOpportunity


def find_opportunity(db: Session, opportunity_id: str) -> Opportunity:
    """Return the listing or answer 404. A malformed id is a 404 too (PostgreSQL would reject it)."""
    try:
        UUID(opportunity_id)
    except ValueError:
        raise HTTPException(404, "Opportunity not found")
    opportunity = db.get(Opportunity, opportunity_id)
    if opportunity is None:
        raise HTTPException(404, "Opportunity not found")
    return opportunity


def find_saved(db: Session, user_id: str, opportunity_id: str) -> SavedOpportunity | None:
    query = select(SavedOpportunity).where(SavedOpportunity.user_id == user_id, SavedOpportunity.opportunity_id == opportunity_id)
    return db.scalar(query)
