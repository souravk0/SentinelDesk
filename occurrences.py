"""Read-only daily rollups over unique, authorized hourly counts."""
import sqlite3
from datetime import date

from reviews import Category, review_database
from classification import classify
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


@router.get("/occurrences/hours")
def occurrence_hours(day: date, event_type: Category) -> dict:
    """Read all contributing hours and their saved decisions in one query."""
    start = f"{day.isoformat()}T00:00:00Z"
    end = f"{day.isoformat()}T23:00:00Z"
    with review_database() as db:
        # The unique hourly key bounds this result to 24 rows. Joining successes
        # separately preserves classification context for failure-only cards.
        rows = db.execute("""
            SELECT h.hour_utc, h.count, h.reviewed, COALESCE(n.note, '') AS note,
                   s.count AS successes
            FROM hourly_events h
            LEFT JOIN review_notes n USING(hour_utc, event_type)
            LEFT JOIN hourly_events s ON s.hour_utc = h.hour_utc
                                      AND s.event_type = 'login_success'
            WHERE h.event_type = ? AND h.hour_utc BETWEEN ? AND ?
            ORDER BY h.hour_utc
        """, (event_type, start, end)).fetchall()

    hours = []
    for row in rows:
        item = dict(row, reviewed=bool(row["reviewed"]))
        item["assessment"] = classify(event_type, item["count"], item.pop("successes"))
        hours.append(item)
    return {"hours": hours, "total": sum(hour["count"] for hour in hours)}
