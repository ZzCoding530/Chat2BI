"""查询审计：记录用户、问句、SQL、结果、耗时（5.4）。"""
from __future__ import annotations

import sqlite3
from datetime import datetime

_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    user TEXT NOT NULL,
    question TEXT NOT NULL,
    sql TEXT,
    status TEXT NOT NULL,
    result_summary TEXT,
    duration_ms INTEGER,
    from_cache INTEGER DEFAULT 0
);
"""


def ensure_table(conn: sqlite3.Connection) -> None:
    conn.execute(_SCHEMA)


def log(
    conn: sqlite3.Connection,
    *,
    user: str,
    question: str,
    status: str,
    sql: str | None = None,
    result_summary: str | None = None,
    duration_ms: int | None = None,
    from_cache: bool = False,
) -> None:
    ensure_table(conn)
    conn.execute(
        "INSERT INTO audit_log(ts, user, question, sql, status, result_summary, "
        "duration_ms, from_cache) VALUES (?,?,?,?,?,?,?,?)",
        (
            datetime.now().isoformat(timespec="seconds"),
            user, question, sql, status, result_summary,
            duration_ms, 1 if from_cache else 0,
        ),
    )
    conn.commit()


def list_logs(conn: sqlite3.Connection, limit: int = 100) -> list[dict]:
    ensure_table(conn)
    rows = conn.execute(
        "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]
