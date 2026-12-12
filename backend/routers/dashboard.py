"""Summary for the home page: profile completeness, counts, deadlines closing soon, top matches."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import User
from backend.recommendations import CLOSING_SOON_DAYS, dashboard
from backend.schemas import DashboardOut

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def get_dashboard(days: int = Query(CLOSING_SOON_DAYS, ge=1, le=365),
                  user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return dashboard(db, user, days)
