"""Collection pipeline: download -> normalize -> insert or update -> deactivate removed listings.

Each source runs on its own: if one fails, its error is recorded and the others continue.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from backend.collectors.base import BaseCollector
from backend.collectors.curated import CuratedCollector
from backend.collectors.greenhouse import GreenhouseCollector
from backend.collectors.lever import LeverCollector
from backend.config import get_settings
from backend.models import CollectionRun, Opportunity
from backend.normalization import normalize

logger = logging.getLogger(__name__)
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def configured_collectors() -> list[BaseCollector]:
    settings = get_settings()
    timeout = settings.collector_timeout_seconds
    collectors: list[BaseCollector] = [GreenhouseCollector(board, timeout) for board in settings.csv(settings.greenhouse_boards)]
    collectors += [LeverCollector(site, timeout) for site in settings.csv(settings.lever_sites)]
    if settings.curated_data_path:
        collectors.append(CuratedCollector(PROJECT_ROOT / settings.curated_data_path))
    return collectors


def _store(db: Session, values: dict) -> bool:
    """Insert or update one listing. Returns False when it was skipped as a duplicate."""
    existing = db.scalar(select(Opportunity).where(Opportunity.source == values["source"], Opportunity.external_id == values["external_id"]))
    if existing is not None:
        for key, value in values.items():
            setattr(existing, key, value)
        return True
    # The same job published through another source has the same organization|title|location fingerprint.
    duplicate = db.scalar(select(Opportunity).where(Opportunity.fingerprint == values["fingerprint"], Opportunity.active.is_(True)))
    if duplicate is not None:
        duplicate.last_verified_at = values["last_verified_at"]
        return False
    db.add(Opportunity(**values))
    db.flush()  # make the new row visible to the duplicate check of the next record
    return True


def refresh_opportunities(db: Session, collectors: list[BaseCollector] | None = None) -> CollectionRun:
    run = CollectionRun()
    db.add(run)
    db.commit()

    for collector in collectors if collectors is not None else configured_collectors():
        try:
            records = collector.collect()
            run.sources_succeeded += 1
            run.records_seen += len(records)
            seen: set[str] = set()
            for raw in records:
                values = normalize(raw)
                seen.add(values["external_id"])
                if _store(db, values):
                    run.records_upserted += 1
            if seen:  # listings this source no longer publishes are hidden, not deleted
                db.execute(update(Opportunity)
                           .where(Opportunity.source == collector.source_name, Opportunity.external_id.not_in(seen))
                           .values(active=False))
            db.commit()
        except Exception as exc:  # one broken source must not stop the others
            db.rollback()
            run = db.get(CollectionRun, run.id)
            run.sources_failed += 1
            run.errors = [*(run.errors or []), f"{collector.source_name}: {exc}"]
            logger.exception("Collector failed: %s", collector.source_name)
            db.commit()

    run = db.get(CollectionRun, run.id)
    run.completed_at = datetime.now(timezone.utc)
    run.status = "completed" if run.sources_failed == 0 else ("partial" if run.sources_succeeded else "failed")
    db.commit()
    db.refresh(run)
    return run
