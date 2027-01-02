"""Coverage and recorded activity for UTC periods of authorized imports."""
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Query

import events
from reviews import Category

router = APIRouter(prefix="/api/events")


def validate_day(day: str, now: datetime) -> date:
    try:
        selected = date.fromisoformat(day)
    except ValueError:
        raise HTTPException(422, "Invalid UTC day.") from None
    if selected.isoformat() != day or selected > now.date():
        raise HTTPException(422, "Choose a UTC day through today in YYYY-MM-DD format.")

    return selected


def history(end: str, days: int, event_type: Category | None) -> list[dict]:
    now = datetime.now(timezone.utc)
    last = validate_day(end, now)
    if last.toordinal() < days:
        raise HTTPException(422, "Window extends before the calendar.")
    first = last - timedelta(days=days - 1)
    # A single bounded query keeps daily totals, pending groups and hourly rows
    # consistent even if the next import commits while the timeline is open.
    by_day = {}
    with closing(sqlite3.connect(events.DATABASE)) as db:
        events.initialize_events(db)
        records = db.execute("""
            SELECT r.hour_utc, COUNT(*), SUM(r.count),
                   SUM(CASE WHEN h.reviewed = 0 THEN 1 ELSE 0 END)
            FROM reported_counts r
            LEFT JOIN hourly_events h USING (hour_utc, event_type)
            WHERE r.hour_utc BETWEEN ? AND ? AND (? IS NULL OR r.event_type = ?)
            GROUP BY r.hour_utc
        """, (f"{first}T00:00:00Z", f"{last}T23:00:00Z", event_type, event_type))
        for stamp, categories, count, pending in records:
            hours = by_day.setdefault(stamp[:10], {})
            hours[int(stamp[11:13])] = (categories, count, pending)

    results = []
    for offset in range(days):
        selected = first + timedelta(days=offset)
        observed = by_day.get(selected.isoformat(), {})
        results.append(summarize(selected, observed, event_type, now))
    return results


def summarize(selected: date, observed: dict, event_type: Category | None, now: datetime) -> dict:
    expected = 1 if event_type else len(events.CATEGORIES)
    # Exclude future hours. The current hour may still have an incomplete count.
    elapsed = now.hour + 1 if selected == now.date() else 24
    hours = []
    for hour in range(elapsed):
        categories, count, pending = observed.get(hour, (0, None, 0))
        hours.append({"hour": hour, "categories": categories, "count": count, "pending": pending})
    return {
        "day": selected.isoformat(),
        "pending": sum(row["pending"] for row in hours),
        "hours": hours,
        "expected_categories": expected,
        "reported": len(observed),
        "active": sum(count > 0 for _, count, _ in observed.values()),
        "missing": elapsed - len(observed),
        "partial": sum(categories < expected for categories, _, _ in observed.values()),
        "total": sum(count for _, count, _ in observed.values()) if observed else None,
        "current_day": selected == now.date(),
    }


@router.get("/volume")
def volume(day: str, event_type: Category | None = None) -> dict:
    return history(day, 1, event_type)[0]


@router.get("/history")
def timeline(end: str, days: int = Query(7, ge=1, le=31),
             event_type: Category | None = None) -> list[dict]:
    return history(end, days, event_type)
