"""SQLite application tracker."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

from .models import Job

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    key          TEXT PRIMARY KEY,
    source       TEXT, company TEXT, job_id TEXT,
    title        TEXT, location TEXT, url TEXT, apply_url TEXT,
    description  TEXT, posted_at TEXT,
    first_seen   TEXT,
    score        INTEGER,
    score_detail TEXT,
    status       TEXT DEFAULT 'new',   -- new | rejected | shortlisted | filled | applied | needs_manual | skipped | interview | offer | declined
    note         TEXT DEFAULT '',
    updated_at   TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    key TEXT, at TEXT, status TEXT, note TEXT
);
"""

STATUSES = ["new", "rejected", "shortlisted", "filled", "applied", "needs_manual",
            "skipped", "interview", "offer", "declined"]


class Tracker:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def upsert_job(self, job: Job) -> bool:
        """Insert if new. Returns True when the job wasn't seen before."""
        now = datetime.now().isoformat(timespec="seconds")
        cur = self.conn.execute(
            """INSERT OR IGNORE INTO jobs (key, source, company, job_id, title, location, url,
               apply_url, description, posted_at, first_seen, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (job.key, job.source, job.company, job.job_id, job.title, job.location, job.url,
             job.apply_url, job.description, job.posted_at, now, now))
        self.conn.commit()
        return cur.rowcount == 1

    def set_score(self, key: str, score: int, detail: dict, status: str) -> None:
        self.conn.execute(
            "UPDATE jobs SET score=?, score_detail=?, status=?, updated_at=? WHERE key=? AND status IN ('new','rejected','shortlisted')",
            (score, json.dumps(detail), status, datetime.now().isoformat(timespec="seconds"), key))
        self.conn.commit()

    def set_status(self, key: str, status: str, note: str = "") -> None:
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}")
        now = datetime.now().isoformat(timespec="seconds")
        self.conn.execute("UPDATE jobs SET status=?, note=?, updated_at=? WHERE key=?",
                          (status, note, now, key))
        self.conn.execute("INSERT INTO events (key, at, status, note) VALUES (?,?,?,?)",
                          (key, now, status, note))
        self.conn.commit()

    def get(self, ref: str) -> sqlite3.Row | None:
        """Look up by full key or by rowid shown in `list`."""
        if ref.isdigit():
            return self.conn.execute("SELECT rowid, * FROM jobs WHERE rowid=?", (int(ref),)).fetchone()
        return self.conn.execute("SELECT rowid, * FROM jobs WHERE key=?", (ref,)).fetchone()

    def by_status(self, *statuses: str, min_score: int = 0, limit: int = 100) -> list[sqlite3.Row]:
        q = ",".join("?" * len(statuses))
        return self.conn.execute(
            f"SELECT rowid, * FROM jobs WHERE status IN ({q}) AND COALESCE(score,0) >= ? "
            f"ORDER BY score DESC, first_seen DESC LIMIT ?",
            (*statuses, min_score, limit)).fetchall()

    def applied_today(self) -> int:
        today = date.today().isoformat()
        return self.conn.execute(
            "SELECT COUNT(*) FROM events WHERE status IN ('applied','filled') AND at LIKE ?",
            (today + "%",)).fetchone()[0]

    def all_rows(self) -> list[sqlite3.Row]:
        return self.conn.execute("SELECT rowid, * FROM jobs ORDER BY first_seen").fetchall()
