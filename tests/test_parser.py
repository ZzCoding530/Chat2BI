"""解析器测试：语义理解 + 歧义澄清（亮点四）。"""
from __future__ import annotations

from app.parser import parse, parse_time


def test_sales_amount_ambiguous():
    r = parse("上个月华东区销售额按城市排名")
    assert r.query is None
    assert len(r.clarifications) == 1
    c = r.clarifications[0]
    assert c.key == "销售额"
    assert [o.value for o in c.options] == ["gmv", "actual_amount"]


def test_sales_amount_resolved_gmv():
    r = parse("上个月华东区销售额按城市排名", {"销售额": "gmv"})
    q = r.query
    assert q is not None
    assert q.metric == "gmv"
    assert q.dimensions == ["city"]
    assert q.filters[0].field == "region" and q.filters[0].value == "华东区"
    assert q.time_range.label == "上个月"
    assert q.intent == "ranking"


def test_sales_amount_resolved_actual():
    r = parse("销售额按城市排名", {"销售额": "actual_amount"})
    assert r.query.metric == "actual_amount"


def test_time_ambiguous_recent():
    r = parse("最近销售额趋势")
    keys = [c.key for c in r.clarifications]
    assert "最近" in keys


def test_time_recent_resolved():
    r = parse("最近GMV趋势", {"最近": "30"})
    q = r.query
    assert q.time_range.label == "最近30天"


def test_trend_with_gmv():
    r = parse("最近7天每日GMV趋势")
    q = r.query
    assert q.metric == "gmv"
    assert q.dimensions == ["order_date"]
    assert q.intent == "trend"
    assert q.time_range.label == "最近7天"


def test_ratio_category_quantity():
    r = parse("各品类销量占比")
    q = r.query
    assert q.metric == "quantity"
    assert q.dimensions == ["category"]
    assert q.intent == "ratio"


def test_metric_only_city_filter():
    r = parse("上海GMV")
    q = r.query
    assert q.metric == "gmv"
    assert q.intent == "metric"
    assert q.filters[0].field == "city" and q.filters[0].value == "上海"


def test_sensitive_salary():
    r = parse("查员工工资")
    q = r.query
    assert q.metric == "salary"
    assert q.sensitive is True


def test_sensitive_phone_detail():
    r = parse("查员工手机号")
    q = r.query
    assert q.metric == "phone"
    assert q.intent == "detail"
    assert q.sensitive is True


def test_parse_time_last_month():
    tr, _ = parse_time("上个月", {})
    assert tr.label == "上个月"
    assert tr.start.isoformat() == "2026-07-01"
    assert tr.end.isoformat() == "2026-08-01"


def test_parse_time_last_quarter():
    tr, _ = parse_time("上季度", {})
    assert tr.start.isoformat() == "2026-04-01"
    assert tr.end.isoformat() == "2026-07-01"
