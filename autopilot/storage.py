import json
import os
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path


@contextmanager
def db():
    path = Path(os.getenv("AUTOPILOT_DB", "state/autopilot.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    connection.row_factory = sqlite3.Row
    try:
        with connection:
            yield connection
    finally:
        connection.close()


def init():
    with db() as conn:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS requests (
            id TEXT PRIMARY KEY, created REAL NOT NULL, mode TEXT NOT NULL,
            prompt_hash TEXT NOT NULL, tier TEXT NOT NULL, model TEXT NOT NULL,
            initial TEXT NOT NULL, job TEXT, status TEXT NOT NULL,
            lease_until REAL, attempts INTEGER NOT NULL DEFAULT 0,
            baseline REAL NOT NULL, verification_cost REAL NOT NULL DEFAULT 0,
            score REAL, threshold REAL, reason TEXT, corrected TEXT,
            feedback TEXT
        );
        CREATE INDEX IF NOT EXISTS pending_requests ON requests(mode, status, created);
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY, value TEXT NOT NULL
        );
        """)


def claim(mode: str):
    now = time.time()
    with db() as conn:
        conn.execute("BEGIN IMMEDIATE")
        conn.execute("""
            UPDATE requests SET status='error', reason='Verification lease expired', job=NULL, initial=json_remove(initial, '$.text')
            WHERE mode=? AND status='running' AND lease_until<? AND attempts>=3
        """, (mode, now))
        return conn.execute("""
            UPDATE requests SET status='running', attempts=attempts+1, lease_until=?
            WHERE id = (
                SELECT id FROM requests WHERE mode=? AND
                (status='queued' OR (status='running' AND lease_until<?))
                ORDER BY created LIMIT 1
            ) RETURNING *
        """, (now + 600, mode, now)).fetchone()


def finish(row, *, status, score=None, threshold=None, reason=None, corrected=None,
           feedback=None, baseline=None):
    with db() as conn:
        conn.execute("""
            UPDATE requests SET status=?, score=?, initial=json_remove(initial, '$.text'),
            threshold=?, reason=?, corrected=?, feedback=?, job=NULL,
            baseline=COALESCE(?,baseline)
            WHERE id=? AND status='running' AND attempts=?
        """, (status, score, threshold, reason, corrected, feedback, baseline,
              row["id"], row["attempts"]))


def get_setting(key, default=None):
    with db() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def set_setting(key, value):
    with db() as conn:
        conn.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", (key, json.dumps(value)))


def stats(mode: str):
    with db() as conn:
        rows = [dict(row) for row in conn.execute("""
            SELECT id, created, tier, model, status, baseline, verification_cost, score,
                   threshold, json_extract(initial, '$.estimated_cost_usd') AS routed_cost,
                   json_extract(initial, '$.latency_ms') AS latency_ms,
                   json_extract(initial, '$.estimated_tokens') AS estimated_tokens,
                   json_extract(initial, '$.input_tokens') AS input_tokens,
                   json_extract(initial, '$.output_tokens') AS output_tokens
            FROM requests WHERE mode=? ORDER BY created
        """, (mode,))]
    estimated_cost = sum(row["routed_cost"] + row["verification_cost"] for row in rows)
    baseline = sum(row["baseline"] for row in rows)
    graded = [row for row in rows if row["score"] is not None]
    escalations = sum(row["status"] == "escalated" for row in graded)
    return {
        "mode": mode, "requests": len(rows), "estimated_cost_usd": estimated_cost,
        "estimated_baseline_usd": baseline, "estimated_savings_usd": baseline - estimated_cost,
        "estimated_savings_pct": (1 - estimated_cost / baseline) * 100 if baseline else None,
        "verified": len(graded), "escalations": escalations,
        "quality_pass_pct": sum(row["status"] == "passed" for row in graded) / len(graded) * 100 if graded else None,
        "verification_errors": sum(row["status"] == "error" for row in rows),
        "rows": rows,
    }
