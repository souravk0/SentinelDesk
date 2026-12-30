import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from catalog_store import DB, SOURCE, initialize
from events import event_summary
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
app.include_router(occurrence_router)
app.mount("/static", StaticFiles(directory=ROOT / "static"))


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


Status = Literal["Known", "Unknown"]


@app.get("/api/inbox")
def inbox(status: Status | None = None) -> dict:

    with closing(sqlite3.connect(DB)) as db:
        db.row_factory = sqlite3.Row
        # Pin both reads to one snapshot if a CLI refresh runs concurrently.
        db.execute("BEGIN")
        catalog = dict(db.execute("SELECT version, released, total, refresh FROM catalog").fetchone())
        rows = [dict(row) for row in db.execute(
            "SELECT * FROM alerts WHERE ? IS NULL OR status = ? ORDER BY observed DESC, id DESC LIMIT 25",
            (status, status))]
        return {"catalog": {**catalog, "source": SOURCE}, "advisories": rows}


@app.get("/api/alerts")
def alerts(status: Status | None = None) -> list[dict]:
    return inbox(status)["advisories"]


@app.get("/api/events/summary")
def local_event_summary() -> dict:
    return event_summary()
