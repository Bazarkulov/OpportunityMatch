"""Listings, the personalized feed, and the match for a single listing."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import Opportunity, User
from backend.recommendations import build_recommendation, open_opportunities, opportunity_out, recommend, saved_ids
from backend.routers.common import find_opportunity, find_saved
from backend.schemas import OpportunityOut, RecommendationOut

router = APIRouter(prefix="/api", tags=["opportunities"])
PROFILE_REQUIRED = "Create a profile before requesting recommendations"


@router.get("/opportunities", response_model=list[OpportunityOut])
def list_opportunities(limit: int = Query(50, ge=1, le=500), offset: int = Query(0, ge=0),
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    saved = saved_ids(db, user.id)
    query = open_opportunities().order_by(Opportunity.deadline.asc().nullslast(), Opportunity.title).offset(offset).limit(limit)
    return [opportunity_out(row, row.id in saved) for row in db.scalars(query)]


@router.get("/opportunities/{opportunity_id}", response_model=OpportunityOut)
def get_opportunity(opportunity_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    opportunity = find_opportunity(db, opportunity_id)
    return opportunity_out(opportunity, find_saved(db, user.id, opportunity_id) is not None)


@router.get("/recommendations", response_model=list[RecommendationOut])
def recommendations(
    limit: int = Query(50, ge=1, le=500),
    include_ineligible: bool = Query(False, description="Also return listings with a failed requirement, ranked last, so the reasons can be shown."),
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    if user.profile is None:
        raise HTTPException(409, PROFILE_REQUIRED)
    return recommend(db, user, include_ineligible)[:limit]


@router.get("/recommendations/{opportunity_id}", response_model=RecommendationOut)
def recommendation(opportunity_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    opportunity = find_opportunity(db, opportunity_id)
    if user.profile is None:
        raise HTTPException(409, PROFILE_REQUIRED)
    return build_recommendation(user.profile, opportunity, find_saved(db, user.id, opportunity_id) is not None)

