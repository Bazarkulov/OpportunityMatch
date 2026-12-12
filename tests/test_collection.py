"""The collection pipeline: upsert, deduplication, deactivation and fault isolation."""
from sqlalchemy import select

from backend.collection import refresh_opportunities
from backend.collectors.base import CollectorError
from backend.database import SessionLocal
from backend.models import Opportunity
from backend.normalization import RawOpportunity


class FakeCollector:
    def __init__(self, records, name="fake:public"):
        self.records, self.source_name = records, name

    def collect(self):
        return self.records


class BrokenCollector:
    source_name = "broken:source"

    def collect(self):
        raise CollectorError("broken:source: timeout")


def posting(external_id="one", title="Research Intern", source="fake:public"):
    return RawOpportunity(external_id, title, "Real University", source, f"https://example.edu/jobs/{external_id}", "Remote", "Undergraduate Python research internship")


def all_rows(db):
    return db.scalars(select(Opportunity).order_by(Opportunity.external_id)).all()


def test_refresh_updates_instead_of_duplicating():
    with SessionLocal() as db:
        first = refresh_opportunities(db, [FakeCollector([posting()])])
        second = refresh_opportunities(db, [FakeCollector([posting()])])
        assert first.records_upserted == 1 and second.records_upserted == 1
        assert len(all_rows(db)) == 1


def test_listing_removed_from_source_is_deactivated():
    with SessionLocal() as db:
        refresh_opportunities(db, [FakeCollector([posting("one"), posting("two", "Data Intern")])])
        refresh_opportunities(db, [FakeCollector([posting("one")])])
        assert [(r.external_id, r.active) for r in all_rows(db)] == [("one", True), ("two", False)]


def test_same_job_from_two_sources_is_stored_once():
    with SessionLocal() as db:
        run = refresh_opportunities(db, [FakeCollector([posting(source="a")], "a"), FakeCollector([posting(source="b")], "b")])
        assert run.records_seen == 2 and run.records_upserted == 1
        assert len(all_rows(db)) == 1


def test_one_failing_source_does_not_stop_the_others():
    with SessionLocal() as db:
        run = refresh_opportunities(db, [BrokenCollector(), FakeCollector([posting()])])
        assert run.status == "partial"
        assert run.sources_failed == 1 and run.sources_succeeded == 1
        assert "timeout" in run.errors[0]
        assert len(all_rows(db)) == 1
