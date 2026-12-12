"""The signed-in student's matching profile."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import StudentProfile, User
from backend.schemas import ProfileOut, ProfileUpdate

router = APIRouter(prefix="/api/profile", tags=["profile"])


@router.get("", response_model=ProfileOut)
def get_profile(user: User = Depends(get_current_user)):
    if user.profile is None:
        raise HTTPException(404, "Profile not created")
    return user.profile


@router.put("", response_model=ProfileOut)
def save_profile(payload: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    values = payload.model_dump()
    if user.profile is None:
        profile = StudentProfile(user_id=user.id, **values)
        db.add(profile)
    else:
        profile = user.profile
        for key, value in values.items():
            setattr(profile, key, value)
    db.commit()
    db.refresh(profile)
    return profile
