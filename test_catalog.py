"""Integration checks using the published KEV projection in a temporary database."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import server
from catalog_store import ROOT, initialize, refresh
from kev_validation import FIELDS


class CatalogTest(unittest.TestCase):
    def test_last_good_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            db = Path(folder) / "test.sqlite"
            source = Path(folder) / "input.json"
            with closing(sqlite3.connect(db)) as connection:
                initialize(connection)
            with patch.object(server, "DB", db):
                original = server.inbox()
                self.assertEqual(original["catalog"]["total"], 1867)
                self.assertEqual(len(original["advisories"]), 25)
                rows = json.loads((ROOT / "catalog.json").read_bytes())
                records = [{field: row[key] for key, field in FIELDS.items()} for row in rows]
                document = dict(count=len(rows), vulnerabilities=records,
                                dateReleased=original["catalog"]["released"],
                                catalogVersion=original["catalog"]["version"])
                for invalid in (b"{", json.dumps(dict(document, count=1)).encode(),
                                json.dumps(dict(document, catalogVersion="bad")).encode()):
                    source.write_bytes(invalid)
                    self.assertFalse(refresh(str(source), db))
                    with closing(sqlite3.connect(db)) as connection:
                        initialize(connection)
                        stored = connection.execute("SELECT COUNT(*) FROM alerts").fetchone()
                        self.assertEqual(stored, (1867,))
                    result = server.inbox()
                    self.assertEqual(result["catalog"]["refresh"], "failed")
                    self.assertEqual(result["advisories"], original["advisories"])
                source.write_text(json.dumps(document))
                self.assertTrue(refresh(str(source), db))
                self.assertEqual(server.inbox()["catalog"]["refresh"], "imported")
                self.assertTrue(all(row["status"] == "Known" for row in server.alerts("Known")))


class SearchTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient

        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db = folder / "search.sqlite"
        self.enterContext(patch.object(server, "DB", self.db))
        self.client = self.enterContext(TestClient(server.app))
        self.records = json.loads((ROOT / "catalog.json").read_bytes())

    def test_search_and_paging(self):
        for term in (" microsoft ", "WINDOWS", "Microsoft Windows", "%", "_", "no-such-product"):
            for status in ("Known", "Unknown"):
                expected = [row for row in self.records if row["status"] == status and
                            term.strip().casefold() in (row["vendor"] + " " + row["product"]).casefold()]
                expected.sort(key=lambda row: (row["observed"], row["id"]), reverse=True)
                for page in (1, 2):
                    result = self.client.get("/api/inbox", params={
                        "q": term, "status": status, "page": page}).json()
                    self.assertEqual(result["matches"], len(expected))
                    self.assertEqual(result["advisories"], expected[(page-1)*25:page*25])

    def test_invalid_request(self):
        for params in ({"page": 0}, {"q": "x" * 101}, {"status": "invalid"}):
            self.assertEqual(self.client.get("/api/inbox", params=params).status_code, 422)

    def test_legacy_migration_and_failed_refresh(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.execute("ALTER TABLE alerts DROP COLUMN vendor")
            initialize(db)
        before = server.inbox(q="Microsoft")
        self.assertEqual(before["catalog"]["missing_vendors"], 0)
        self.assertGreater(before["matches"], 25)
        self.assertFalse(refresh(str(self.db.parent / "absent"), self.db))
        after = server.inbox(q="Microsoft")
        self.assertEqual(after["catalog"]["refresh"], "failed")
        self.assertEqual(after["advisories"], before["advisories"])

    def test_inclusive_and_open_bounds(self):
        day = max(row["observed"] for row in self.records)
        for params in (dict(start=day), dict(start=day, end=day), dict(end="2020-01-01"),
                       dict(start="2024-02-29", end="2024-02-29")):
            result = self.client.get("/api/inbox", params=params)
            self.assertEqual(result.status_code, 200)
            expected = [row for row in self.records
                        if params.get("start", "") <= row["observed"] <= params.get("end", "9999")]
            self.assertEqual(result.json()["matches"], len(expected))
            self.assertCountEqual(result.json()["advisories"], expected)

    def test_reject_invalid_ranges(self):
        for params in (dict(start="2025-02-29"), dict(end="2024-04-31"), dict(start=""),
                       dict(end="20241231"), dict(start="2026-01-01", end="2025-12-31")):
            self.assertEqual(self.client.get("/api/inbox", params=params).status_code, 422)

    def test_combined_date_pagination(self):
        params = dict(start="2021-01-01", end="2026-01-01", q="Microsoft", status="Known")
        expected = [row for row in self.records if row["status"] == "Known"
                    and "microsoft" in (row["vendor"] + " " + row["product"]).casefold()
                    and params["start"] <= row["observed"] <= params["end"]]
        expected.sort(key=lambda row: (row["observed"], row["id"]), reverse=True)
        self.assertGreater(len(expected), 25)
        for page in (1, 2):
            result = self.client.get("/api/inbox", params=params | dict(page=page)).json()
            self.assertEqual(result["matches"], len(expected))
            self.assertEqual(result["advisories"], expected[(page-1)*25:page*25])

    def test_months_reconcile_with_real_catalog_across_pages(self):
        from collections import Counter

        expected = Counter((r["observed"][:7], r["status"]) for r in self.records)
        page = self.client.get("/api/inbox").json()
        self.assertEqual(page["trends"], self.client.get("/api/inbox?page=2").json()["trends"])
        self.assertEqual(page["trends"][0]["end"], page["catalog"]["released"][:10])
        self.assertEqual(len(page["trends"]), 62)
        for row in page["trends"]:
            for status in ("Known", "Unknown"):
                self.assertEqual(row[status.lower()], expected[row["month"], status])
        self.assertEqual(sum(expected.values()), page["matches"])

    def test_partial_months_and_quiet_intervals(self):
        params = dict(start="2024-02-15", end="2024-03-12", q="no-such-product-987654")
        page = self.client.get("/api/inbox", params=params).json()
        self.assertEqual(page["trends"], [
            dict(month="2024-03", start="2024-03-01", end="2024-03-12", known=0, unknown=0),
            dict(month="2024-02", start="2024-02-15", end="2024-02-29", known=0, unknown=0),
        ])
        self.assertEqual(self.client.get("/api/inbox?start=2099-01-01").json()["trends"], [])

    def test_trend_filters_share_the_inbox_scope(self):
        for status in ("Known", "Unknown"):
            params = dict(q="Microsoft", status=status, start="2023-01-01", end="2026-01-01")
            result = self.client.get("/api/inbox", params=params).json()
            expected = [r for r in self.records if r["status"] == status
                        and params["start"] <= r["observed"] <= params["end"]
                        and "Microsoft" in r["vendor"] + " " + r["product"]]
            self.assertEqual(sum(m[status.lower()] for m in result["trends"]), len(expected))
            self.assertEqual(result["matches"], len(expected))
