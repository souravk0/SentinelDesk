"""Coverage and recorded activity for one UTC day of authorized imports."""
import sqlite3
from contextlib import closing
from datetime import date, datetime, timezone

from fastapi import APIRouter, HTTPException

import events
from reviews import Category

router = APIRouter(prefix="/api/events")


@router.get("/volume")
def volume(day: str, event_type: Category | None = None) -> dict:
    now = datetime.now(timezone.utc)
    try:
        selected = date.fromisoformat(day)
    except ValueError:
        raise HTTPException(422, "Invalid UTC day.") from None
    if selected.isoformat() != day or selected > now.date():
        raise HTTPException(422, "Choose a UTC day through today in YYYY-MM-DD format.")

    with closing(sqlite3.connect(events.DATABASE)) as db:
        events.initialize_events(db)
        records = db.execute("""
            SELECT hour_utc, COUNT(*), SUM(count) FROM reported_counts
            WHERE hour_utc BETWEEN ? AND ? AND (? IS NULL OR event_type = ?)
            GROUP BY hour_utc
        """, (day + "T00:00:00Z", day + "T23:00:00Z", event_type, event_type))
        observed = {int(hour[11:13]): (categories, count) for hour, categories, count in records}

    expected = 1 if event_type else len(events.CATEGORIES)
    # Exclude future hours. The current hour may still have an incomplete count.
    elapsed = now.hour + 1 if selected == now.date() else 24
    hours = []
    for hour in range(elapsed):
        categories, count = observed.get(hour, (0, None))
        hours.append({"hour": hour, "categories": categories, "count": count})
    return {
        "hours": hours,
        "expected_categories": expected,
        "reported": len(observed),
        "active": sum(count > 0 for _, count in observed.values()),
        "missing": elapsed - len(observed),
        "partial": sum(categories < expected for categories, _ in observed.values()),
        "total": sum(count for _, count in observed.values()) if observed else None,
        "current_day": selected == now.date(),
    }
