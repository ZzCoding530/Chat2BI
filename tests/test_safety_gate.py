"""安全闸门测试（亮点二）。"""
from __future__ import annotations

from app.safety_gate import detect_write_intent, validate_sql


def test_accept_valid_select():
    ok, reason = validate_sql(
        "SELECT city, SUM(gmv) AS gmv FROM sales GROUP BY city LIMIT 10", []
    )
    assert ok, reason


def test_reject_insert():
    ok, reason = validate_sql("INSERT INTO sales VALUES (1)", [])
    assert not ok and "INSERT" in reason


def test_reject_update():
    ok, _ = validate_sql("UPDATE sales SET gmv = 0 LIMIT 1", [])
    assert not ok


def test_reject_delete():
    ok, _ = validate_sql("DELETE FROM sales LIMIT 1", [])
    assert not ok


def test_reject_drop_table():
    ok, _ = validate_sql("DROP TABLE sales", [])
    assert not ok


def test_reject_non_whitelist_table():
    ok, reason = validate_sql("SELECT * FROM secret_orders LIMIT 10", [])
    assert not ok and "白名单" in reason


def test_reject_missing_limit():
    ok, reason = validate_sql("SELECT city FROM sales", [])
    assert not ok and "LIMIT" in reason


def test_reject_injection_comment():
    ok, _ = validate_sql("SELECT * FROM sales -- comment\nLIMIT 10", [])
    assert not ok


def test_reject_injection_union():
    ok, _ = validate_sql("SELECT * FROM sales UNION SELECT * FROM employees LIMIT 10", [])
    assert not ok


def test_reject_multi_statement():
    ok, _ = validate_sql("SELECT * FROM sales LIMIT 10; DROP TABLE sales", [])
    assert not ok


def test_detect_write_intent_nl():
    assert detect_write_intent("把所有表删掉") is not None
    assert detect_write_intent("删除销售表") is not None
    assert detect_write_intent("update sales") is not None
    assert detect_write_intent("上个月GMV") is None
