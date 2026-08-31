"""FastAPI 接口层测试。"""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app


def _client():
    return TestClient(create_app(db_path=":memory:"))


def test_health():
    with _client() as c:
        assert c.get("/api/health").json() == {"status": "ok"}


def test_query_success():
    with _client() as c:
        r = c.post("/api/query", json={"question": "上海GMV", "user": "anonymous"})
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "success"
        assert body["chart"]["type"] == "metric"


def test_query_clarification_then_resolve():
    with _client() as c:
        r = c.post("/api/query", json={"question": "销售额按城市排名"})
        assert r.json()["status"] == "clarification"
        r2 = c.post(
            "/api/query/clarify",
            json={"question": "销售额按城市排名", "answers": {"销售额": "actual_amount"}},
        )
        assert r2.json()["status"] == "success"
        assert "actual_amount" in r2.json()["sql"]


def test_query_sensitive_blocked():
    with _client() as c:
        r = c.post("/api/query", json={"question": "查员工手机号", "user": "anonymous"})
        assert r.json()["status"] == "blocked"


def test_schema_endpoint():
    with _client() as c:
        body = c.get("/api/schema").json()
        assert len(body["tables"]) == 2
        names = {f["name"] for f in body["fields"]}
        assert {"gmv", "actual_amount", "salary", "phone"} <= names


def test_audit_endpoint():
    with _client() as c:
        c.post("/api/query", json={"question": "上海GMV"})
        logs = c.get("/api/audit").json()["logs"]
        assert any(l["question"] == "上海GMV" for l in logs)
