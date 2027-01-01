"""Monthly counts from the same filtered SQLite snapshot as the inbox."""
import calendar
import sqlite3
from datetime import date


def monthly_additions(db: sqlite3.Connection, predicate: str, params: dict,
                      released: str) -> list[dict]:
    """Include quiet months inside the catalog window, never after release."""
    first = db.execute("SELECT MIN(observed) FROM alerts").fetchone()[0]
    if not first:
        return []
    lower = max(first, params["start"] or first)
    upper = min(released[:10], params["end"] or released[:10])
    if lower > upper:
        return []

    # Only the server's fixed predicate is interpolated. User values stay bound.
    rows = db.execute("""
        SELECT substr(observed, 1, 7) AS month,
               SUM(status = 'Known') AS known, SUM(status = 'Unknown') AS unknown
        FROM alerts """ + predicate + " GROUP BY month", params)
    counts = {row["month"]: (row["known"], row["unknown"]) for row in rows}
    months = []
    year, month = map(int, upper[:7].split("-"))
    while year > 0:
        key = f"{year:04}-{month:02}"
        if key < lower[:7]:
            break
        last_day = calendar.monthrange(year, month)[1]
        known, unknown = counts.get(key, (0, 0))
        months.append({
            "month": key, "known": known, "unknown": unknown,
            "start": max(lower, key + "-01"),
            "end": min(upper, date(year, month, last_day).isoformat()),
        })
        if month == 1:
            year, month = year - 1, 12
        else:
            month -= 1
    return months
