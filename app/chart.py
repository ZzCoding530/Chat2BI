"""结果展示：图表类型自动匹配 + 一句解读（5.3）。"""
from __future__ import annotations

from .models import StructuredQuery


def _fmt(v) -> str:
    if isinstance(v, float):
        return f"{v:,.2f}"
    if isinstance(v, int):
        return f"{v:,}"
    return str(v)


def choose_chart_type(query: StructuredQuery) -> str:
    """趋势折线、占比饼、排名柱状、明细表格、单值卡片。"""
    if query.intent == "trend":
        return "line"
    if query.intent == "ratio":
        return "pie"
    if query.intent == "detail":
        return "table"
    if query.intent == "metric":
        return "metric"
    # ranking：有非时间分组维度则柱状，否则单值
    if any(d != "order_date" for d in query.dimensions):
        return "bar"
    return "metric"


def _dim_value(row: dict, query: StructuredQuery) -> str:
    for d in query.dimensions:
        if d in row:
            return str(row[d])
    return next((str(v) for k, v in row.items() if k != query.metric), "")


def build_interpretation(
    query: StructuredQuery,
    chart_type: str,
    rows: list,
) -> str:
    """基于数据生成一句解读，不编造数据外的判断。"""
    if not rows:
        return "查询无结果，请调整过滤条件或时间范围。"

    metric = query.metric
    values = [r[metric] for r in rows if metric in r and isinstance(r[metric], (int, float))]

    if chart_type in ("bar", "pie") and values:
        top = rows[0]
        dim = _dim_value(top, query)
        total = sum(values)
        share = (top[metric] / total * 100) if total else 0
        top_val = _fmt(top[metric])
        if chart_type == "pie":
            return f"「{dim}」占比最高，为 {share:.1f}%（{top_val}）。"
        return f"「{dim}」最高，为 {top_val}，占总和 {share:.1f}%。"

    if chart_type == "line" and values:
        peak = max(rows, key=lambda r: r.get(metric, 0))
        dim = _dim_value(peak, query)
        return f"「{dim}」最高，为 {_fmt(peak[metric])}。"

    if chart_type == "metric" and values:
        return f"「{query.metric_label}」为 {_fmt(values[0])}。"

    if chart_type == "table":
        return f"共 {len(rows)} 条明细记录。"

    return f"共 {len(rows)} 条结果。"
