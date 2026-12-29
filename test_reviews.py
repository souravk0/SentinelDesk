"""Isolated fixtures for the review API. All writes use temporary SQLite files."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import events
import server
from test_events import HEADER, ROW


class ReviewTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(events, "DATABASE", Path(folder) / "events.sqlite"))
        self.client = TestClient(server.app)
        self.source = Path(folder) / "fixture.csv"
        self.source.write_text(HEADER + ROW + ROW.replace("FAILURE", "SUCCESS"))
        events.import_counts(self.source, authorized=True)
        self.decision = dict(hour_utc=ROW.split(",")[0], event_type="login_failure",
                             reviewed=True, note="Monitor trend")

    def test_filters(self):
        hour = self.decision["hour_utc"]
        query = dict(start=hour, end=hour, event_type="login_failure")
        result = self.client.get("/api/events", params=query).json()
        self.assertEqual(len(result["items"]), 1)
        for bad in (dict(end="2025-01-01T00:00:00Z"), dict(start="bad"), dict(event_type="other")):
            self.assertEqual(self.client.get("/api/events", params=query | bad).status_code, 422)

    def test_repeat_reject_and_reimport(self):
        for _ in range(2):
            self.assertEqual(self.client.put("/api/events/review", json=self.decision).status_code, 200)
        for bad in (dict(note="unapproved"), dict(extra=True), dict(reviewed="yes")):
            response = self.client.put("/api/events/review", json=self.decision | bad)
            self.assertEqual(response.status_code, 422)
        missing = self.decision | dict(event_type="account_lockout")
        self.assertEqual(self.client.put("/api/events/review", json=missing).status_code, 404)
        self.assertEqual(events.import_counts(self.source, authorized=True), 0)
        items = self.client.get("/api/events").json()["items"]
        assessment = items[0].pop("assessment")
        self.assertEqual(assessment["priority"], "Routine")
        self.assertEqual(items[0], self.decision | dict(count=3))
        self.assertFalse(items[1]["reviewed"])

    def test_context_is_independent_of_filters_and_hour(self):
        self.source.write_text(HEADER + ROW.replace("01:00", "02:00"))
        events.import_counts(self.source, authorized=True)
        groups = self.client.get("/api/events?event_type=login_failure").json()["items"]
        self.assertEqual(groups[0]["assessment"]["rule"], "missing-context")
        self.assertEqual(groups[1]["assessment"]["rule"], "failure-share")
        self.assertNotIn("successes", groups[1])

    def test_priority_before_pagination(self):
        rows = [f"2025-01-02T{hour:02}:00:00Z,account_lockout,1" for hour in range(12)]
        rows.append("2025-01-01T00:00:00Z,account_lockout,3")
        self.source.write_text(HEADER + "\n".join(rows))
        events.import_counts(self.source, authorized=True)
        first = self.client.get("/api/events?order=priority").json()
        second = self.client.get("/api/events?order=priority&offset=10").json()
        groups = first["items"] + second["items"]
        self.assertTrue(first["more"])
        self.assertFalse(second["more"])
        self.assertEqual(len({(g["event_type"], g["hour_utc"]) for g in groups}), 15)
        self.assertEqual([g["assessment"]["priority"] for g in groups],
                         ["Elevated", "Unknown"] + ["Routine"] * 13)
        self.assertEqual(len(self.client.get("/api/events?priority=Elevated").json()["items"]), 1)

    def test_review_filter_keeps_context(self):
        success = self.decision | dict(event_type="login_success")
        self.client.put("/api/events/review", json=success)
        pending = self.client.get("/api/events?reviewed=false&priority=Routine").json()
        self.assertEqual(len(pending["items"]), 1)
        self.assertEqual(pending["items"][0]["assessment"]["rule"], "failure-share")
        done = self.client.get("/api/events?reviewed=true&priority=Unknown").json()
        self.assertEqual(len(done["items"]), 1)
        for param in ("order=bad", "priority=bad", "reviewed=bad"):
            self.assertEqual(self.client.get("/api/events?" + param).status_code, 422)
