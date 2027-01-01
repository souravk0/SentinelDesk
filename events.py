"""Import authorized, pre-aggregated CSV counts. Never retain raw input."""
import argparse
import re
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DATABASE = Path(__file__).with_name("events.sqlite")
CATEGORIES = {"login_failure", "login_success", "account_lockout"}
MAX_BYTES = 512_000
Bucket = tuple[str, str, int]


def parse_export(source: Path, *, include_zeros: bool = False) -> list[Bucket]:
    if not source.is_file():
        raise ValueError("Choose a regular file.")
    with source.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES or not raw.isascii():
        raise ValueError("Expected an ASCII file of at most 512000 bytes.")
    lines = raw.decode("ascii").replace("\r\n", "\n").removesuffix("\n").split("\n")
    if not 2 <= len(lines) <= 10001 or lines[0] != "hour_utc,event_type,count":
        raise ValueError("Check the three-column header and 1–10000 row limit.")

    buckets = []
    seen = set()
    for number, line in enumerate(lines[1:], 2):
        match = re.fullmatch(r"(\d{4}-\d\d-\d\dT\d\d:00:00Z),([A-Za-z_]+),(0|[1-9]\d{0,6})", line)
        if not match:
            raise ValueError(f"Invalid fields on line {number}.")
        hour, category, count = match.groups()
        if count == "0" and not include_zeros:
            raise ValueError(f"Explicit zero requires --include-zeros on line {number}.")
        category = category.lower()
        try:
            timestamp = datetime.fromisoformat(hour)
        except ValueError:
            raise ValueError(f"Invalid UTC hour on line {number}.") from None
        if timestamp > datetime.now(timezone.utc) or category not in CATEGORIES:
            raise ValueError(f"Future hour or unsupported event type on line {number}.")
        if (hour, category) in seen:
            raise ValueError(f"Duplicate hour and type on line {number}.")
        seen.add((hour, category))
        buckets.append((hour, category, int(count)))
    return buckets


def initialize_events(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS hourly_events (
        hour_utc TEXT, event_type TEXT, count INTEGER NOT NULL CHECK(count > 0),
        reviewed INTEGER NOT NULL DEFAULT 0 CHECK(reviewed IN (0,1)),
        PRIMARY KEY(hour_utc, event_type))""")


    # Keep zero observations out of the positive-only review and occurrence tables.
    db.execute("""CREATE TABLE IF NOT EXISTS zero_reports (
        hour_utc TEXT, event_type TEXT, PRIMARY KEY(hour_utc, event_type))""")
    db.execute("""CREATE VIEW IF NOT EXISTS reported_counts AS
        SELECT hour_utc, event_type, count FROM hourly_events
        UNION ALL SELECT hour_utc, event_type, 0 FROM zero_reports""")


def import_counts(source: Path, *, authorized: bool, include_zeros: bool = False) -> int:
    if not authorized:
        raise ValueError("Confirm authorization before importing.")
    buckets = parse_export(source, include_zeros=include_zeros)
    with closing(sqlite3.connect(DATABASE)) as db, db:
        initialize_events(db)
        # Replays leave review decisions intact. Reject conflicting counts atomically.
        db.execute("BEGIN IMMEDIATE")
        for hour, category, count in buckets:
            previous = db.execute(
                "SELECT count FROM reported_counts WHERE hour_utc=? AND event_type=?",
                (hour, category),
            ).fetchone()
            if previous and previous[0] != count:
                raise ValueError("Conflicting count for an existing hour and type.")
            if previous:
                continue
            if count == 0:
                db.execute("INSERT INTO zero_reports VALUES (?, ?)", (hour, category))
            else:
                db.execute("INSERT INTO hourly_events(hour_utc,event_type,count,reviewed) VALUES (?, ?, ?, 0)", (hour, category, count))
        return db.total_changes


def event_summary() -> dict:
    with closing(sqlite3.connect(DATABASE)) as db:
        initialize_events(db)
        db.row_factory = sqlite3.Row
        return dict(db.execute("""SELECT COUNT(*) AS buckets, COALESCE(SUM(count),0) AS total,
            MAX(hour_utc) AS latest,
            (SELECT MAX(hour_utc) FROM reported_counts) AS latest_report
            FROM hourly_events""").fetchone())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("--authorized", action="store_true", required=True,
                        help="I have permission to process these aggregate counts.")
    parser.add_argument("--include-zeros", action="store_true",
                        help="The export explicitly measured zero for these hour/category pairs.")
    args = parser.parse_args()
    try:
        added = import_counts(args.export, authorized=args.authorized, include_zeros=args.include_zeros)
        print(f"New hourly reports: {added}")
    except ValueError as error:
        parser.error(str(error))
    except (OSError, sqlite3.Error):
        parser.error("Unable to read the export or save counts locally.")
