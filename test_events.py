"""Isolated test fixtures only. No production telemetry."""
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import events
from server import local_event_summary

HEADER = "hour_utc,event_type,count\n"
ROW = "2025-01-01T01:00:00Z,LOGIN_FAILURE,3\n"


class ImportTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source = Path(folder.name) / "fixture.csv"
        self.database = Path(folder.name) / "fixture.sqlite"
        self.enterContext(patch.object(events, "DATABASE", self.database))

    def ingest(self, rows: str) -> int:
        self.source.write_text(HEADER + rows)
        return events.import_counts(self.source, authorized=True)

    def test_authorization_before_file_access(self):
        with self.assertRaisesRegex(ValueError, "authorization"):
            events.import_counts(self.source, authorized=False)

    def test_rejection(self):
        for invalid in ("", ROW * 2, ROW.replace("01:00", "01:12"),
                        ROW.replace("2025", "2999"), ROW.replace("3", "0"),
                        ROW.replace("FAILURE", "OTHER"), ROW.rstrip() + ",extra",
                        ROW.replace("01-01", "02-30"), "x" * 512001):
            with self.subTest(length=len(invalid)), self.assertRaises(ValueError):
                self.ingest(invalid)
        self.assertEqual(local_event_summary()["buckets"], 0)

    def test_atomic_conflict_and_review_preservation(self):
        self.assertEqual(self.ingest(ROW), 1)
        db = sqlite3.connect(self.database)
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE hourly_events SET reviewed=1")
        self.assertEqual(self.ingest(ROW.replace("LOGIN_FAILURE", "login_failure")), 0)
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            self.ingest(ROW.replace("01:00", "02:00") + ROW.replace(",3", ",5"))
        self.assertEqual(local_event_summary()["total"], 3)
        self.assertEqual(db.execute("SELECT reviewed FROM hourly_events").fetchall(), [(1,)])
