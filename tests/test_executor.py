"""执行器与报错自修复测试（亮点三）。"""
from __future__ import annotations

import sqlite3

from app import executor, sql_generator
from app.parser import parse


def test_execute_success(conn):
    q = parse("上海GMV").query
    er = executor.execute(q, conn)
    assert er.ok
    assert er.attempts == 1
    assert len(er.rows) == 1
    assert "gmv" in er.rows[0]


def test_self_repair_recovers(conn, monkeypatch):
    """第一次生成 SQL 执行报错，自修复后第二次成功。"""
    q = parse("上海GMV").query
    real = sql_generator.generate_sql
    calls = {"n": 0}

    def fake(query, repair_hint=None):
        calls["n"] += 1
        if calls["n"] == 1:
            return "SELECT SUM(nonexistent) AS gmv FROM sales LIMIT 10", []
        return real(query, repair_hint)

    monkeypatch.setattr(sql_generator, "generate_sql", fake)
    er = executor.execute(q, conn)
    assert er.ok
    assert er.attempts == 2
    assert calls["n"] == 2


def test_self_repair_persistent_failure(conn, monkeypatch):
    """持续报错，最多 2 轮自修复后返回明确错误。"""
    q = parse("上海GMV").query

    def fake(query, repair_hint=None):
        return "SELECT SUM(nonexistent) AS gmv FROM sales LIMIT 10", []

    monkeypatch.setattr(sql_generator, "generate_sql", fake)
    er = executor.execute(q, conn)
    assert not er.ok
    assert er.attempts == 3  # 1 次初试 + 2 轮自修复
    assert "nonexistent" in er.error


def test_gate_block_never_executes(conn, monkeypatch):
    """安全闸门拦截的 SQL 绝不执行、绝不重试。"""
    q = parse("上海GMV").query

    def fake(query, repair_hint=None):
        return "INSERT INTO sales VALUES (1)", []

    monkeypatch.setattr(sql_generator, "generate_sql", fake)
    er = executor.execute(q, conn)
    assert er.blocked is True
    assert er.attempts == 1


def test_derive_repair_hint():
    assert executor._derive_repair_hint(sqlite3.OperationalError("no such column: x")) == "qualify"
    assert executor._derive_repair_hint(sqlite3.OperationalError("syntax error near")) == "simplify"
    assert executor._derive_repair_hint(sqlite3.OperationalError("other")) is None
