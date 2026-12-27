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
