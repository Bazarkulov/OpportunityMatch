"""Greenhouse public Job Board API: https://developers.greenhouse.io/job-board.html"""
from __future__ import annotations

from backend.collectors.base import BaseCollector, CollectorError
from backend.normalization import RawOpportunity, clean_html, is_student_opportunity


class GreenhouseCollector(BaseCollector):
    def __init__(self, board: str, timeout: float = 20.0):
        super().__init__(timeout)
        self.board = board
        self.source_name = f"greenhouse:{board}"

    def collect(self) -> list[RawOpportunity]:
        base = f"https://boards-api.greenhouse.io/v1/boards/{self.board}"
        board = self.get_json(base)
        data = self.get_json(f"{base}/jobs?content=true")
        if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
            raise CollectorError(f"{self.source_name}: unexpected response")
        organization = board.get("name", self.board) if isinstance(board, dict) else self.board

        results = []
        for job in data["jobs"]:
            content = job.get("content") or ""
            if not is_student_opportunity(job.get("title", ""), clean_html(content)):
                continue
            location = (job.get("location") or {}).get("name")
            # Greenhouse exposes updated_at but no original publication date, so published_at stays empty.
            results.append(RawOpportunity(str(job["id"]), job["title"], organization, self.source_name,
                                          job["absolute_url"], location, content, None, job))
        return results
