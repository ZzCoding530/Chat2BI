"""SQL 执行器：安全闸门通过后执行，报错进入自修复（亮点三）。

自修复：执行报错时把错误信息作为上下文回灌生成器重新生成，最多重试
MAX_REPAIR_ROUNDS 轮；仍失败则返回明确错误。安全闸门拦截的 SQL 绝不执行。
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from . import config, sql_generator
from .models import StructuredQuery
from .safety_gate import validate_sql


@dataclass
class ExecuteResult:
    ok: bool
    rows: list = field(default_factory=list)
    columns: list = field(default_factory=list)
    sql: str = ""
    params: list = field(default_factory=list)
    blocked: bool = False
    block_reason: str = ""
    error: str = ""
    attempts: int = 0


def _derive_repair_hint(err: Exception) -> str | None:
    msg = str(err).lower()
    if "no such column" in msg or "ambiguous column" in msg or "no such table" in msg:
        return "qualify"
    if "syntax error" in msg:
        return "simplify"
    return None


def execute(
    query: StructuredQuery,
    conn: sqlite3.Connection,
    max_rounds: int | None = None,
) -> ExecuteResult:
    """生成 SQL -> 过闸门 -> 执行，失败自修复重试。"""
    max_rounds = config.MAX_REPAIR_ROUNDS if max_rounds is None else max_rounds
    last_error: Exception | None = None
    repair_hint: str | None = None

    for attempt in range(max_rounds + 1):
        sql, params = sql_generator.generate_sql(query, repair_hint=repair_hint)
        ok, reason = validate_sql(sql, params)
        if not ok:
            return ExecuteResult(
                ok=False, blocked=True, block_reason=reason,
                sql=sql, params=params, attempts=attempt + 1,
            )
        try:
            cur = conn.execute(sql, params)
            rows = [dict(r) for r in cur.fetchall()]
            columns = [d[0] for d in cur.description] if cur.description else []
            return ExecuteResult(
                ok=True, rows=rows, columns=columns,
                sql=sql, params=params, attempts=attempt + 1,
            )
        except sqlite3.Error as e:
            last_error = e
            repair_hint = _derive_repair_hint(e)

    return ExecuteResult(
        ok=False, error=str(last_error), attempts=max_rounds + 1,
    )
