"""图表选择与解读测试（5.3）。"""
from __future__ import annotations

from app.chart import build_interpretation, choose_chart_type
from app.parser import parse


def test_chart_type_ranking():
    assert choose_chart_type(parse("上个月华东区GMV按城市排名").query) == "bar"


def test_chart_type_trend():
    assert choose_chart_type(parse("最近7天每日GMV趋势").query) == "line"


def test_chart_type_ratio():
    assert choose_chart_type(parse("各品类销量占比").query) == "pie"


def test_chart_type_detail():
    assert choose_chart_type(parse("华东区销售明细").query) == "table"


def test_chart_type_metric():
    assert choose_chart_type(parse("上海GMV").query) == "metric"


def test_interpretation_bar():
    q = parse("上个月华东区GMV按城市排名").query
    rows = [{"city": "南京", "gmv": 300.0}, {"city": "苏州", "gmv": 200.0}]
    text = build_interpretation(q, "bar", rows)
    assert "南京" in text and "60.0%" in text


def test_interpretation_pie():
    q = parse("各品类销量占比").query
    rows = [{"category": "数码", "quantity": 50}, {"category": "家电", "quantity": 50}]
    text = build_interpretation(q, "pie", rows)
    assert "50.0%" in text


def test_interpretation_line():
    q = parse("最近7天每日GMV趋势").query
    rows = [
        {"order_date": "2026-08-23", "gmv": 100.0},
        {"order_date": "2026-08-24", "gmv": 200.0},
    ]
    text = build_interpretation(q, "line", rows)
    assert "2026-08-24" in text


def test_interpretation_table():
    q = parse("华东区销售明细").query
    text = build_interpretation(q, "table", [{"a": 1}, {"a": 2}])
    assert "2 条" in text


def test_interpretation_empty():
    q = parse("上海GMV").query
    text = build_interpretation(q, "metric", [])
    assert "无结果" in text
