"""服务编排端到端测试。"""
from __future__ import annotations

from app import audit, service


def test_clarification_flow(conn, cache_store):
    r = service.handle_query("上个月华东区销售额按城市排名", "anonymous", conn=conn, cache_store=cache_store)
    assert r["status"] == "clarification"
    assert r["clarifications"][0]["key"] == "销售额"


def test_success_flow(conn, cache_store):
    r = service.handle_query(
        "上个月华东区销售额按城市排名", "anonymous", {"销售额": "gmv"},
        conn=conn, cache_store=cache_store,
    )
    assert r["status"] == "success"
    assert r["chart"]["type"] == "bar"
    assert r["sql"].startswith("SELECT")
    assert "understood" in r
    assert len(r["data"]) == 4  # 华东区 4 个城市


def test_sensitive_blocked(conn, cache_store):
    r = service.handle_query("查员工工资", "anonymous", conn=conn, cache_store=cache_store)
    assert r["status"] == "blocked"
    assert "敏感" in r["reason"]


def test_sensitive_allowed_for_admin(conn, cache_store):
    r = service.handle_query("查员工工资", "admin", conn=conn, cache_store=cache_store)
    assert r["status"] == "success"
    assert "salary" in r["sql"]


def test_write_intent_blocked(conn, cache_store):
    r = service.handle_query("把所有表删掉", "anonymous", conn=conn, cache_store=cache_store)
    assert r["status"] == "blocked"


def test_cache_hit(conn, cache_store):
    args = dict(conn=conn, cache_store=cache_store)
    q = "最近7天每日GMV趋势"
    r1 = service.handle_query(q, "anonymous", **args)
    r2 = service.handle_query(q, "anonymous", **args)
    assert r1["status"] == "success"
    assert r1["from_cache"] is False
    assert r2["from_cache"] is True


def test_audit_logged(conn, cache_store):
    service.handle_query("上海GMV", "anonymous", conn=conn, cache_store=cache_store)
    logs = audit.list_logs(conn)
    assert any(l["question"] == "上海GMV" and l["status"] == "success" for l in logs)
