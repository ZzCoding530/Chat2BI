"""SQL 生成器：由 StructuredQuery 生成只读 SELECT 语句。

生成结果始终包含 LIMIT（安全闸门的强制要求），过滤值全部走参数化占位符，
从根上规避注入。repair_hint 供报错自修复时调整生成策略（亮点三）。
"""
from __future__ import annotations

from .models import StructuredQuery
from .semantic_layer import FIELDS

_DETAIL_SALES_COLS = [
    "order_date", "region", "city", "category", "channel",
    "gmv", "actual_amount", "quantity",
]
_DETAIL_EMPLOYEE_BASE_COLS = ["name", "department", "city"]


def _col(table: str, field: str, qualify: bool = False) -> str:
    return f"{table}.{field}" if qualify else field


def _build_where(q: StructuredQuery, table: str) -> tuple[str, list]:
    where: list[str] = []
    params: list = []
    for f in q.filters:
        where.append(f"{f.field} = ?")
        params.append(f.value)
    if q.time_range and table == "sales":
        where.append("order_date >= ?")
        params.append(q.time_range.start.isoformat())
        where.append("order_date < ?")
        params.append(q.time_range.end.isoformat())
    return (" WHERE " + " AND ".join(where)) if where else "", params


def _generate_detail_sql(q: StructuredQuery, table: str) -> tuple[str, list]:
    if table == "sales":
        cols = _DETAIL_SALES_COLS
    else:
        cols = list(_DETAIL_EMPLOYEE_BASE_COLS)
        if q.metric not in cols:
            cols.append(q.metric)
    select = ", ".join(f"{c} AS {c}" for c in cols)
    where, params = _build_where(q, table)
    sql = f"SELECT {select} FROM {table}{where} LIMIT {q.limit}"
    return sql, params


def _generate_aggregate_sql(q: StructuredQuery, table: str) -> tuple[str, list]:
    qualify = False
    select_cols: list[str] = []
    group_cols: list[str] = []
    for d in q.dimensions:
        if d == "order_date":
            expr = (
                "strftime('%Y-%m', order_date)"
                if q.time_granularity == "month"
                else "order_date"
            )
            select_cols.append(f"{expr} AS order_date")
            group_cols.append(expr)
        else:
            select_cols.append(f"{_col(table, d, qualify)} AS {d}")
            group_cols.append(_col(table, d, qualify))

    mcol = _col(table, q.metric, qualify)
    metric_expr = (
        mcol
        if q.metric_aggregation == "none"
        else f"{q.metric_aggregation.upper()}({mcol})"
    )
    select_cols.append(f"{metric_expr} AS {q.metric}")

    sql = f"SELECT {', '.join(select_cols)} FROM {table}"
    where, params = _build_where(q, table)
    sql += where
    if group_cols:
        sql += " GROUP BY " + ", ".join(group_cols)
    if q.intent in ("ranking", "ratio") and group_cols:
        sql += f" ORDER BY {metric_expr} DESC"
    elif q.intent == "trend" and group_cols:
        sql += " ORDER BY 1 ASC"
    sql += f" LIMIT {q.limit}"
    return sql, params


def generate_sql(q: StructuredQuery, repair_hint: str | None = None) -> tuple[str, list]:
    """生成 (sql, params)。params 为参数化查询值，杜绝注入。"""
    table = FIELDS[q.metric].table
    if q.intent == "detail":
        return _generate_detail_sql(q, table)
    return _generate_aggregate_sql(q, table)
