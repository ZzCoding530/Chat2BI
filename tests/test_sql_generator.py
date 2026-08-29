"""SQL 生成器测试。"""
from __future__ import annotations

from app.parser import parse
from app.sql_generator import generate_sql


def test_ranking_sql():
    q = parse("上个月华东区GMV按城市排名").query
    sql, params = generate_sql(q)
    assert "GROUP BY city" in sql
    assert "ORDER BY SUM(gmv) DESC" in sql
    assert "LIMIT 10" in sql
    assert params == ["华东区", "2026-07-01", "2026-08-01"]


def test_trend_sql():
    q = parse("最近7天每日GMV趋势").query
    sql, params = generate_sql(q)
    assert "GROUP BY order_date" in sql
    assert "ORDER BY 1 ASC" in sql
    assert params == ["2026-08-23", "2026-08-31"]


def test_month_granularity():
    q = parse("按月GMV趋势").query
    sql, _ = generate_sql(q)
    assert "strftime('%Y-%m', order_date)" in sql


def test_ratio_sql():
    q = parse("各品类销量占比").query
    sql, _ = generate_sql(q)
    assert "SUM(quantity)" in sql
    assert "GROUP BY category" in sql
    assert "ORDER BY SUM(quantity) DESC" in sql


def test_detail_sales_sql():
    q = parse("华东区销售明细").query
    sql, params = generate_sql(q)
    assert "FROM sales" in sql
    assert "GROUP BY" not in sql
    assert params == ["华东区"]


def test_detail_employees_phone():
    q = parse("查员工手机号").query
    sql, _ = generate_sql(q)
    assert "FROM employees" in sql
    assert "phone" in sql
    assert "name" in sql


def test_metric_only_sql():
    q = parse("上海GMV").query
    sql, params = generate_sql(q)
    assert "SUM(gmv)" in sql
    assert params == ["上海"]
