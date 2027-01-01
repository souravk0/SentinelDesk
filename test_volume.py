"""Isolated coverage fixtures only. No operational data."""
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

import events
from server import app
from test_events import HEADER, ROW

ZERO = ROW.replace(",3", ",0")
URL = "/api/events/volume?day=2025-01-01"


class VolumeTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(events, "DATABASE", root / "test.sqlite"))
        self.file = root / "fixture.csv"
        self.client = TestClient(app)

    def ingest(self, rows):
        self.file.write_text(HEADER + rows)
        return events.import_counts(self.file, authorized=True, include_zeros=True)

    def test_absent_is_not_zero(self):
        result = self.client.get(URL).json()
        self.assertIsNone(result["total"])
        self.assertEqual(result["missing"], 24)
        self.assertTrue(all(hour["count"] is None for hour in result["hours"]))

    def test_zero_is_not_a_review_item(self):
        self.assertEqual(self.ingest(ZERO), 1)
        self.assertEqual(self.ingest(ZERO), 0)
        self.assertEqual(self.client.get("/api/events").json()["items"], [])
        result = self.client.get(URL).json()
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["reported"], 1)
        self.assertEqual(result["active"], 0)
        self.assertEqual(result["hours"][1]["count"], 0)
        self.assertIsNone(result["hours"][2]["count"])

    def test_mixed_coverage_and_filter(self):
        self.ingest(ROW + ZERO.replace("FAILURE", "SUCCESS") +
                    ZERO.replace("LOGIN_FAILURE", "account_lockout") +
                    ZERO.replace("01:00", "02:00"))
        result = self.client.get(URL).json()
        self.assertEqual((result["reported"], result["active"], result["missing"]), (2, 1, 22))
        self.assertEqual(result["partial"], 1)
        self.assertEqual(result["total"], 3)
        filtered = self.client.get(URL + "&event_type=login_success").json()
        self.assertEqual((filtered["reported"], filtered["active"], filtered["partial"]), (1, 0, 0))

    def test_conflict_rolls_back_both_directions(self):
        self.ingest(ZERO)
        with self.assertRaises(ValueError):
            self.ingest(ROW.replace("01:00", "02:00") + ROW)
        self.assertEqual(self.client.get(URL).json()["reported"], 1)
        self.ingest(ROW.replace("01:00", "02:00"))
        with self.assertRaises(ValueError):
            self.ingest(ZERO.replace("01:00", "02:00"))

    def test_validation_and_current_hour(self):
        for query in ("day=2025-02-29", "day=9999-01-01", "day=20250101",
                      "day=2025-01-01&event_type=other"):
            self.assertEqual(self.client.get("/api/events/volume?" + query).status_code, 422)
        instant = datetime(2025, 1, 1, 2, 10, tzinfo=timezone.utc)
        with patch("volume.datetime") as clock:
            clock.now.return_value = instant
            self.assertEqual(len(self.client.get(URL).json()["hours"]), 3)
