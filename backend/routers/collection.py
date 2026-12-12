"""Optional HTTP trigger for collection. Disabled unless COLLECTION_ADMIN_TOKEN is set."""
import hmac

from fastapi import APIRouter, Depends, Header, HTTPException
from sqlalchemy.orm import Session

from backend.collection import refresh_opportunities
from backend.config import get_settings
from backend.database import get_db
from backend.schemas import CollectionResult

router = APIRouter(prefix="/api/collection", tags=["collection"])


@router.post("/refresh", response_model=CollectionResult)
def refresh(x_collection_key: str | None = Header(None), db: Session = Depends(get_db)):
    expected = get_settings().collection_admin_token
    if not expected or not x_collection_key or not hmac.compare_digest(expected, x_collection_key):
        raise HTTPException(403, "Collection endpoint is disabled or the key is invalid; use `python -m backend.collect` instead")
    run = refresh_opportunities(db)
    return CollectionResult(run_id=run.id, status=run.status, sources_succeeded=run.sources_succeeded, sources_failed=run.sources_failed,
                            records_seen=run.records_seen, records_upserted=run.records_upserted, errors=run.errors or [])
