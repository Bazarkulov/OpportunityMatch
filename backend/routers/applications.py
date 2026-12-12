"""Application tracker: the student's applications move through planning -> applied -> interview ->
offer or rejected. An application comes from a listing in the app or is added by hand."""
from __future__ import annotations

from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import case, select
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.dependencies import get_current_user
from backend.models import APPLICATION_STATUSES, Application, Opportunity, User
from backend.routers.common import find_opportunity
from backend.schemas import ApplicationCreate, ApplicationOut, ApplicationUpdate

router = APIRouter(prefix="/api/applications", tags=["applications"])


def find_application(db: Session, user: User, application_id: str) -> Application:
    try:
        UUID(application_id)
    except ValueError:
        raise HTTPException(404, "Application not found")
    application = db.get(Application, application_id)
    if application is None or application.user_id != user.id:
        raise HTTPException(404, "Application not found")
    return application


def application_out(db: Session, application: Application) -> dict:
    opportunity = db.get(Opportunity, application.opportunity_id) if application.opportunity_id else None
    return {
        "id": application.id, "opportunity_id": application.opportunity_id, "title": application.title,
        "organization": application.organization, "url": application.url, "status": application.status,
        "deadline": application.deadline, "applied_on": application.applied_on, "notes": application.notes,
        "sample": bool(opportunity and opportunity.sample), "updated_at": application.updated_at,
    }


def set_status(application: Application, status: str) -> None:
    application.status = status
    if status != "planning" and application.applied_on is None:
        application.applied_on = date.today()  # moving past "planning" means it was sent


@router.get("", response_model=list[ApplicationOut])
def list_applications(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    stage = case({status: index for index, status in enumerate(APPLICATION_STATUSES)}, value=Application.status)
    query = (select(Application).where(Application.user_id == user.id)
             .order_by(stage, Application.deadline.asc().nulls_last(), Application.updated_at.desc()))
    return [application_out(db, row) for row in db.scalars(query)]


@router.post("", response_model=ApplicationOut, status_code=201)
def add_application(body: ApplicationCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.opportunity_id:
        opportunity = find_opportunity(db, body.opportunity_id)
        existing = db.scalar(select(Application).where(Application.user_id == user.id, Application.opportunity_id == opportunity.id))
        if existing is not None:
            raise HTTPException(409, "You are already tracking this application")
        application = Application(user_id=user.id, opportunity_id=opportunity.id, title=opportunity.title,
                                  organization=opportunity.organization, url=opportunity.source_url,
                                  deadline=body.deadline or opportunity.deadline, notes=body.notes)
    else:
        application = Application(user_id=user.id, title=body.title, organization=body.organization, url=body.url,
                                  deadline=body.deadline, notes=body.notes)
    set_status(application, body.status)
    if body.status == "planning":
        application.applied_on = None
    db.add(application)
    db.commit()
    return application_out(db, application)


@router.patch("/{application_id}", response_model=ApplicationOut)
def update_application(application_id: str, body: ApplicationUpdate,
                       user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    application = find_application(db, user, application_id)
    fields = body.model_dump(exclude_unset=True)
    for name in ("title", "organization"):
        if fields.get(name) is not None:
            setattr(application, name, " ".join(fields[name].split()))
    for name in ("url", "notes", "deadline", "applied_on"):
        if name in fields:
            value = fields[name]
            setattr(application, name, value.strip() or None if isinstance(value, str) else value)
    if fields.get("status"):
        set_status(application, fields["status"])
    db.commit()
    return application_out(db, application)


@router.delete("/{application_id}", status_code=204)
def delete_application(application_id: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.delete(find_application(db, user, application_id))
    db.commit()
