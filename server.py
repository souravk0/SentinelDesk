import json
import sqlite3
from contextlib import asynccontextmanager, closing
from pathlib import Path
from typing import Literal

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parent
DB = ROOT / "kev.sqlite"


@asynccontextmanager
async def lifespan(app):
    rows = json.loads((ROOT / "catalog.json").read_bytes())
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS alerts (
            id TEXT PRIMARY KEY, title TEXT, status TEXT, product TEXT,
            observed TEXT, action TEXT)""")
        db.execute("DELETE FROM alerts")
        db.executemany("INSERT INTO alerts VALUES (:id,:title,:status,:product,:observed,:action)", rows)
    yield


app = FastAPI(title="SentinelDesk", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=ROOT / "static"))


@app.get("/")
def home():
    return FileResponse(ROOT / "index.html")


@app.get("/api/alerts")
def alerts(status: Literal["Known", "Unknown"] | None = None):
    with closing(sqlite3.connect(DB)) as db:
        db.row_factory = sqlite3.Row
        return [dict(row) for row in db.execute(
            "SELECT * FROM alerts WHERE ? IS NULL OR status = ? ORDER BY observed DESC, id DESC LIMIT 25",
            (status, status))]
