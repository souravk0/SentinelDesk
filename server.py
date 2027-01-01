import sqlite3
from contextlib import asynccontextmanager, closing
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from catalog_store import DB, SOURCE, initialize
from events import event_summary
from volume import router as volume_router
from trends import monthly_additions
from reviews import router as review_router
from occurrences import router as occurrence_router

ROOT = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    with closing(sqlite3.connect(DB)) as db:
        initialize(db)
    yield


app = FastAPI(title="SentinelDesk", lifespan=lifespan)
app.include_router(review_router)
app.include_router(volume_router)
app.include_router(occurrence_router)
app.mount("/static", StaticFiles(directory=ROOT / "static"))


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


Status = Literal["Known", "Unknown"]


def catalog_date(value: str | None) -> str | None:
    if value is None:
        return None
    try:
        if date.fromisoformat(value).isoformat() == value:
            return value
    except ValueError:
        pass
    raise HTTPException(422, "Use a valid calendar date in YYYY-MM-DD format.")


@app.get("/api/inbox")
def inbox(
    status: Status | None = None,
    q: Annotated[str, Query(max_length=100)] = "",
    start: str | None = None,
    end: str | None = None,
    page: Annotated[int, Query(ge=1, le=2000)] = 1,
) -> dict:

    start, end = catalog_date(start), catalog_date(end)
    if start and end and start > end:
        raise HTTPException(422, "Start date must be on or before end date.")
    with closing(sqlite3.connect(DB)) as db:
        db.row_factory = sqlite3.Row
        # Pin both reads to one snapshot if a CLI refresh runs concurrently.
        db.execute("BEGIN")
        catalog = dict(db.execute("SELECT version, released, total, refresh FROM catalog").fetchone())
        # Literal substring matching keeps punctuation such as % and _ literal.
        db.create_function("fold", 1, str.casefold, deterministic=True)
        predicate = """WHERE (:status IS NULL OR status = :status)
            AND (:start IS NULL OR observed >= :start)
            AND (:end IS NULL OR observed <= :end)
            AND instr(fold(COALESCE(vendor, '') || ' ' || product), :term) > 0"""
        params = {"start": start, "end": end, "status": status, "term": q.strip().casefold(), "offset": (page - 1) * 25}
        trends = monthly_additions(db, predicate, params, catalog["released"])
        matches = sum(row["known"] + row["unknown"] for row in trends)
        catalog["missing_vendors"] = db.execute(
            "SELECT COUNT(*) FROM alerts WHERE vendor IS NULL"
        ).fetchone()[0]
        rows = db.execute(
            "SELECT * FROM alerts " + predicate +
            " ORDER BY observed DESC, id DESC LIMIT 25 OFFSET :offset", params
        )
        return {"catalog": {**catalog, "source": SOURCE}, "matches": matches, "trends": trends,
                "advisories": [dict(row) for row in rows]}


@app.get("/api/alerts")
def alerts(status: Status | None = None) -> list[dict]:
    return inbox(status)["advisories"]


@app.get("/api/events/summary")
def local_event_summary() -> dict:
    return event_summary()
