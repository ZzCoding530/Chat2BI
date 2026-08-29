"""查询服务编排：串起 理解 -> 执行 -> 展示 三条主线。"""
from __future__ import annotations

import sqlite3
import time

from . import audit, cache, chart, executor, parser
from .cache import TTLCache, cache_key
from .config import SENSITIVE_ALLOWED_USERS
from .safety_gate import detect_write_intent


def _duration_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)


def _clarification_to_dict(c) -> dict:
    return {
        "key": c.key,
        "question": c.question,
        "options": [
            {"value": o.value, "label": o.label, "description": o.description}
            for o in c.options
        ],
        "default": c.default,
    }


def handle_query(
    question: str,
    user: str,
    answers: dict | None = None,
    conn: sqlite3.Connection | None = None,
    cache_store: TTLCache | None = None,
) -> dict:
    """处理一次自然语言查询，返回结构化响应字典。"""
    start = time.monotonic()
    answers = answers or {}
    user = user or "anonymous"

    # 1. 写操作/越权意图（自然语言层，安全红线）
    write_reason = detect_write_intent(question)
    if write_reason:
        audit.log(conn, user=user, question=question, status="blocked",
                  result_summary=write_reason, duration_ms=_duration_ms(start))
        return {"status": "blocked", "reason": write_reason}

    # 2. 缓存命中
    ckey = cache_key(question, answers)
    if cache_store is not None:
        cached = cache_store.get(ckey)
        if cached is not None:
            resp = dict(cached)
            resp["from_cache"] = True
            audit.log(conn, user=user, question=question, status="success",
                      sql=resp.get("sql"), result_summary="来自缓存",
                      duration_ms=_duration_ms(start), from_cache=True)
            return resp

    # 3. 语义理解
    parsed = parser.parse(question, answers)
    if parsed.clarifications:
        audit.log(conn, user=user, question=question, status="clarification",
                  result_summary="需澄清", duration_ms=_duration_ms(start))
        return {
            "status": "clarification",
            "clarifications": [_clarification_to_dict(c) for c in parsed.clarifications],
        }

    q = parsed.query

    # 4. 敏感字段权限校验
    if q.sensitive and user not in SENSITIVE_ALLOWED_USERS:
        reason = "拒绝：查询涉及敏感字段（工资/手机号），当前用户无权限"
        audit.log(conn, user=user, question=question, status="blocked",
                  result_summary=reason, duration_ms=_duration_ms(start))
        return {"status": "blocked", "reason": reason, "understood": q.explanation}

    # 5. 生成 SQL -> 安全闸门 -> 执行 -> 自修复
    er = executor.execute(q, conn)
    if er.blocked:
        audit.log(conn, user=user, question=question, status="blocked",
                  sql=er.sql, result_summary=er.block_reason,
                  duration_ms=_duration_ms(start))
        return {
            "status": "blocked", "reason": er.block_reason,
            "sql": er.sql, "understood": q.explanation,
        }
    if not er.ok:
        msg = f"查询失败（已尝试 {er.attempts} 次）：{er.error}"
        audit.log(conn, user=user, question=question, status="error",
                  result_summary=msg, duration_ms=_duration_ms(start))
        return {"status": "error", "message": msg, "understood": q.explanation}

    # 6. 图表 + 解读
    chart_type = chart.choose_chart_type(q)
    interpretation = chart.build_interpretation(q, chart_type, er.rows)

    resp = {
        "status": "success",
        "data": er.rows,
        "columns": er.columns,
        "chart": {"type": chart_type, "data": er.rows},
        "interpretation": interpretation,
        "sql": er.sql,
        "understood": q.explanation,
        "from_cache": False,
        "attempts": er.attempts,
    }

    # 7. 审计 + 缓存
    audit.log(conn, user=user, question=question, status="success",
              sql=er.sql, result_summary=f"{len(er.rows)} 行 / {chart_type}",
              duration_ms=_duration_ms(start))
    if cache_store is not None:
        cache_store.set(ckey, resp)
    return resp
