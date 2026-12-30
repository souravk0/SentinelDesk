"""Read-only daily rollups over unique, authorized hourly counts."""
import sqlite3
from contextlib import closing

from fastapi import APIRouter, Query

import events

router = APIRouter(prefix="/api/events")
PAGE_SIZE = 6


@router.get("/occurrences")
def occurrence_page(page: int = Query(1, ge=1, le=10_000_000)) -> dict:
    # Canonical UTC strings sort chronologically. Group before slicing so an
    # hourly page boundary cannot split a day or hide part of its total.
    with closing(sqlite3.connect(events.DATABASE)) as db:
        events.initialize_events(db)
        db.row_factory = sqlite3.Row
        rows = db.execute("""
            SELECT substr(hour_utc, 1, 10) AS day_utc, event_type,
                   SUM(count) AS occurrences, COUNT(*) AS observed_hours,
                   MIN(hour_utc) AS first_seen_hour, MAX(hour_utc) AS last_seen_hour
            FROM hourly_events
            GROUP BY day_utc, event_type
            ORDER BY day_utc DESC, event_type
            LIMIT ? OFFSET ?
        """, (PAGE_SIZE + 1, (page - 1) * PAGE_SIZE)).fetchall()
    return {"items": [dict(row) for row in rows[:PAGE_SIZE]], "more": len(rows) > PAGE_SIZE}
