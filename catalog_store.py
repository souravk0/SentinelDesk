"""Keep one consistent catalog and its latest refresh status across server restarts."""
import json
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.request import urlopen

from kev_validation import FIELDS, project

ROOT = Path(__file__).resolve().parent
DB = ROOT / "kev.sqlite"
SOURCE = "https://raw.githubusercontent.com/cisagov/kev-data/main/known_exploited_vulnerabilities.json"
MAX_BYTES = 30_000_000


def replace_snapshot(db: sqlite3.Connection, rows: list[dict], version: str,
                     released: str, status: str) -> None:
    # A single transaction prevents a new version label appearing on old rows.
    with db:
        db.execute("DELETE FROM alerts")
        db.executemany(
            "INSERT INTO alerts VALUES (:id,:title,:status,:product,:observed,:action,:vendor)", rows
        )
        db.execute("INSERT OR REPLACE INTO catalog VALUES (1, ?, ?, ?, ?)",
                   (version, released, len(rows), status))


def initialize(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS alerts (
        id TEXT PRIMARY KEY, title TEXT, status TEXT, product TEXT,
        observed TEXT, action TEXT, vendor TEXT)""")
    db.execute("""CREATE TABLE IF NOT EXISTS catalog (
        id INTEGER PRIMARY KEY CHECK(id=1), version TEXT, released TEXT,
        total INTEGER, refresh TEXT)""")
    if "vendor" not in {column[1] for column in db.execute("PRAGMA table_info(alerts)")}:
        # Backfill only exact matches. A newer local release must never be replaced.
        bundled = json.loads((ROOT / "catalog.json").read_bytes())
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("ALTER TABLE alerts ADD COLUMN vendor TEXT")
            db.executemany("""UPDATE alerts SET vendor=:vendor WHERE id=:id AND title=:title
                AND status=:status AND product=:product AND observed=:observed AND action=:action""",
                bundled)
    if db.execute("SELECT 1 FROM catalog").fetchone():
        return
    bundled = json.loads((ROOT / "catalog.json").read_bytes())
    entries = [{field: row[key] for key, field in FIELDS.items()} for row in bundled]
    rows = project({"count": 1867, "vulnerabilities": entries})
    replace_snapshot(db, rows, "2026.12.23", "2026-12-23T17:48:01.4745Z", "bundled")


def read_candidate(source: str) -> tuple[list[dict], str, str]:
    stream = urlopen(SOURCE, timeout=20) if source == "--download" else Path(source).open("rb")
    with stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("File too large")
    data = json.loads(raw)
    version, released = data["catalogVersion"], data["dateReleased"]
    if not re.fullmatch(r"\d{4}\.\d{2}\.\d{2}(?:\.\d+)?", version):
        raise ValueError("Invalid catalog version")
    datetime.strptime(version[:10], "%Y.%m.%d")
    if not released.endswith("Z") or "T" not in released:
        raise ValueError("Expected UTC release timestamp")
    release = datetime.fromisoformat(released)
    rows = project(data)
    if release > datetime.now(timezone.utc) or rows[0]["observed"] > release.date().isoformat():
        raise ValueError("Inconsistent dates")
    return rows, version, released


def refresh(source: str, database: Path = DB) -> bool:
    with closing(sqlite3.connect(database)) as db:
        initialize(db)
        try:
            rows, version, released = read_candidate(source)
            previous = db.execute("SELECT released FROM catalog").fetchone()[0]
            if datetime.fromisoformat(released) < datetime.fromisoformat(previous):
                raise ValueError("Older release")
            status = "downloaded" if source == "--download" else "imported"
            replace_snapshot(db, rows, version, released, status)
        except (ValueError, KeyError, TypeError, AttributeError, OSError, HTTPException,
                sqlite3.Error, RecursionError):
            # Avoid storing file paths, network diagnostics or untrusted input.
            with db:
                db.execute("UPDATE catalog SET refresh='failed'")
            return False
        return True
