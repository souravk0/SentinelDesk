"""Local analyst decisions for existing hourly aggregates."""
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, StrictBool

import events
from classification import Priority, classify

router = APIRouter(prefix="/api/events")
Category = Literal["login_success", "login_failure", "account_lockout"]
Note = Literal["", "Expected activity", "Monitor trend", "Needs follow-up"]


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hour_utc: str
    event_type: Category
    reviewed: StrictBool
    note: Note


@contextmanager
def review_database():
    with closing(sqlite3.connect(events.DATABASE)) as db, db:
        events.initialize_events(db)
        db.row_factory = sqlite3.Row
        # Keep the original import schema compatible with existing installations.
        db.execute("""CREATE TABLE IF NOT EXISTS review_notes (
            hour_utc TEXT, event_type TEXT, note TEXT NOT NULL,
            PRIMARY KEY(hour_utc, event_type))""")
        yield db


def utc_hour(value: str) -> str:
    try:
        parsed = datetime.fromisoformat(value)
        if parsed.strftime("%Y-%m-%dT%H:00:00Z") == value:
            return value
    except ValueError:
        pass
    raise HTTPException(422, "Use an exact UTC hour.")


def review_priority(category: str, count: int, successes: int | None) -> str:
    """Share the explanation rules with SQLite before ordering and paging."""
    return classify(category, count, successes).priority


@router.get("")
def list_events(
    event_type: Category | None = None,
    start: str | None = None,
    end: str | None = None,
    priority: Priority | None = None,
    reviewed: bool | None = None,
    order: Literal["newest", "priority"] = "newest",
    offset: int = Query(0, ge=0, le=100000000),
):
    lower = utc_hour(start) if start else ""
    upper = utc_hour(end) if end else "9999-12-31T23:00:00Z"
    if lower > upper:
        raise HTTPException(422, "Start must precede or equal end.")
    with review_database() as db:
        db.create_function("priority_of", 3, review_priority, deterministic=True)
        # Context comes from the complete hour, even if its successes are reviewed.
        rows = db.execute("""
            WITH groups AS (
                SELECT h.hour_utc, h.event_type, h.count, h.reviewed,
                       COALESCE(n.note, '') AS note, s.count AS successes,
                       priority_of(h.event_type, h.count, s.count) AS rank_label
                FROM hourly_events h
                LEFT JOIN review_notes n USING(hour_utc, event_type)
                LEFT JOIN hourly_events s ON s.hour_utc = h.hour_utc
                                          AND s.event_type = 'login_success'
                WHERE h.hour_utc BETWEEN ? AND ?
                  AND (? IS NULL OR h.event_type = ?)
                  AND (? IS NULL OR h.reviewed = ?)
            )
            SELECT hour_utc, event_type, count, reviewed, note, successes
            FROM groups WHERE ? IS NULL OR rank_label = ?
            ORDER BY CASE WHEN ? = 'priority' THEN
                CASE rank_label WHEN 'Elevated' THEN 0 WHEN 'Unknown' THEN 1 ELSE 2 END
            END, hour_utc DESC, event_type
            LIMIT 11 OFFSET ?
        """, (lower, upper, event_type, event_type, reviewed, reviewed,
              priority, priority, order, offset)).fetchall()
    items = []
    for row in rows[:10]:
        item = dict(row, reviewed=bool(row["reviewed"]))
        item["assessment"] = classify(item["event_type"], item["count"], item.pop("successes"))
        items.append(item)
    return {"items": items, "more": len(rows) > 10}


@router.put("/review")
def save_review(decision: Decision) -> Decision:
    key = (utc_hour(decision.hour_utc), decision.event_type)
    with review_database() as db:
        result = db.execute(
            "UPDATE hourly_events SET reviewed=? WHERE hour_utc=? AND event_type=?",
            (decision.reviewed, *key),
        )
        if not result.rowcount:
            raise HTTPException(404, "Unknown hourly group.")
        db.execute("INSERT OR REPLACE INTO review_notes VALUES (?, ?, ?)", (*key, decision.note))
    return decision
