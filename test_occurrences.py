"""Isolated aggregate fixtures. Never load a user's event database."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import events
from server import app
from test_events import HEADER

URL = "/api/events/occurrences"


class OccurrenceTests(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(events, "DATABASE", folder / "fixture.sqlite"))
        self.source = folder / "fixture.csv"
        self.client = TestClient(app)

    def ingest(self, rows):
        self.source.write_text(HEADER + "\n".join(rows))
        return events.import_counts(self.source, authorized=True)

    def test_empty_and_invalid_page(self):
        self.assertEqual(self.client.get(URL).json(), {"items": [], "more": False})
        self.assertEqual(self.client.get(URL + "?page=0").status_code, 422)

    def test_late_arrival_replay_midnight_and_review(self):
        rows = ["2025-01-01T23:00:00Z,LOGIN_FAILURE,7",
                "2025-01-02T00:00:00Z,login_failure,5",
                "2025-01-01T23:00:00Z,login_success,1"]
        self.ingest(rows)
        decision = dict(hour_utc=rows[0].split(",")[0], event_type="login_failure",
                        reviewed=True, note="Monitor trend")
        self.assertEqual(self.client.put("/api/events/review", json=decision).status_code, 200)
        rows.append("2025-01-01T01:00:00Z,login_failure,3")
        self.assertEqual(self.ingest(rows), 1)
        self.assertEqual(self.ingest(rows), 0)
        groups = self.client.get(URL).json()["items"]
        self.assertEqual([g["occurrences"] for g in groups], [5, 10, 1])
        self.assertEqual(groups[1]["observed_hours"], 2)
        self.assertEqual(groups[1]["first_seen_hour"], "2025-01-01T01:00:00Z")
        self.assertEqual(groups[1]["last_seen_hour"], decision["hour_utc"])
        self.assertNotIn("note", groups[1])
        reviewed = self.client.get("/api/events?reviewed=true").json()["items"]
        self.assertEqual(len(reviewed), 1)
        self.assertEqual(reviewed[0]["note"], decision["note"])

    def test_group_before_paging(self):
        self.ingest([f"2025-01-0{day}T{hour:02}:00:00Z,account_lockout,2"
                     for day in range(1, 8) for hour in range(12)])
        first = self.client.get(URL).json()
        last = self.client.get(URL + "?page=2").json()
        self.assertTrue(first["more"])
        self.assertFalse(last["more"])
        groups = first["items"] + last["items"]
        self.assertEqual(len({g["day_utc"] for g in groups}), 7)
        self.assertEqual([g["occurrences"] for g in groups], [24] * 7)

    def test_inspect_full_day_with_saved_decision_and_context(self):
        rows = [f"2025-01-01T{hour:02}:00:00Z,login_failure,10" for hour in range(24)]
        rows += ["2025-01-01T00:00:00Z,login_success,3",
                 "2025-01-02T00:00:00Z,login_failure,1"]
        self.ingest(rows)
        decision = dict(hour_utc=rows[0].split(",")[0], event_type="login_failure",
                        reviewed=True, note="Monitor trend")
        self.client.put("/api/events/review", json=decision)
        url = URL + "/hours?day=2025-01-01&event_type=login_failure"
        result = self.client.get(url).json()
        self.assertEqual(result["total"], 240)
        hours = result["hours"]
        self.assertEqual([h["hour_utc"] for h in hours], [r.split(",")[0] for r in rows[:24]])
        self.assertTrue(hours[0]["reviewed"])
        self.assertEqual(hours[0]["note"], "Monitor trend")
        self.assertEqual(hours[0]["assessment"]["priority"], "Elevated")
        self.assertEqual(hours[1]["assessment"]["priority"], "Unknown")
        self.assertFalse(hours[1]["reviewed"])
        self.assertEqual(self.client.get(url).json(), result)

    def test_empty_day_and_validation(self):
        url = URL + "/hours?day=2025-01-01&event_type=account_lockout"
        self.assertEqual(self.client.get(url).json(), {"hours": [], "total": 0})
        for invalid in (url.replace("01-01", "02-30"), url.replace("account_lockout", "other")):
            self.assertEqual(self.client.get(invalid).status_code, 422)
