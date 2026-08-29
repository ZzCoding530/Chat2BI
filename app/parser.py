"""自然语言解析器：语义理解（Schema Linking）与歧义澄清。

将用户问句解析为 StructuredQuery；遇到字段多义（如"销售额"）、时间模糊
（"最近"）时返回 ClarificationItem，最多追问一次（亮点四）。
"""
from __future__ import annotations

import re
from datetime import date, timedelta

from . import config
from .models import (
    ClarificationItem,
    ClarificationOption,
    Filter,
    ParseResult,
    StructuredQuery,
    TimeRange,
)
from .semantic_layer import FIELDS, ambiguous_aliases


# ---------- 时间解析 ----------

def _months_ago(today: date, n: int) -> date:
    y, m = today.year, today.month - n
    while m <= 0:
        m += 12
        y -= 1
    return date(y, m, 1)


def _last_month(today: date) -> tuple[date, date]:
    this_first = date(today.year, today.month, 1)
    prev_last = this_first - timedelta(days=1)
    return _month_range(prev_last.year, prev_last.month)


def _month_range(year: int, month: int) -> tuple[date, date]:
    first = date(year, month, 1)
    nxt = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return first, nxt


def _last_quarter(today: date) -> tuple[date, date]:
    q_month = ((today.month - 1) // 3) * 3 + 1
    q_start = date(today.year, q_month, 1)
    prev_last = q_start - timedelta(days=1)
    pq_month = ((prev_last.month - 1) // 3) * 3 + 1
    start = date(prev_last.year, pq_month, 1)
    return start, q_start


def parse_time(question: str, answers: dict) -> tuple[TimeRange | None, ClarificationItem | None]:
    """解析时间范围。返回 (TimeRange|None, 澄清项|None)。"""
    today = config.TODAY
    one = timedelta(days=1)

    # 最近/近 N 天
    m = re.search(r"(最近|近)\s*(\d+)\s*天", question)
    if m:
        n = int(m.group(2))
        return TimeRange(today - timedelta(days=n), today + one, f"最近{n}天"), None
    # 最近/近 N 个月
    m = re.search(r"(最近|近)\s*(\d+)\s*个?月", question)
    if m:
        n = int(m.group(2))
        return TimeRange(_months_ago(today, n), today + one, f"最近{n}个月"), None
    # 上个月 / 上月
    if re.search(r"上个月|上月", question):
        s, e = _last_month(today)
        return TimeRange(s, e, "上个月"), None
    # 上季度
    if re.search(r"上个?季度", question):
        s, e = _last_quarter(today)
        return TimeRange(s, e, "上季度"), None
    # 今年 / 本年
    if re.search(r"今年|本年", question):
        return TimeRange(date(today.year, 1, 1), today + one, "今年"), None
    # 去年
    if re.search(r"去年|上一年", question):
        return TimeRange(date(today.year - 1, 1, 1), date(today.year, 1, 1), "去年"), None
    # 今天 / 昨天
    if re.search(r"今天|今日", question):
        return TimeRange(today, today + one, "今天"), None
    if re.search(r"昨天|昨日", question):
        return TimeRange(today - one, today, "昨天"), None
    # 最近一周 / 本周
    if re.search(r"最近一?周|近一?周|本周", question):
        return TimeRange(today - timedelta(days=7), today + one, "最近7天"), None
    # 最近一个月 / 本月
    if re.search(r"最近一?个月|近一?个月|本月", question):
        return TimeRange(_months_ago(today, 1), today + one, "最近一个月"), None
    # 最近一个季度
    if re.search(r"最近一?个季度|近一?个季度", question):
        return TimeRange(today - timedelta(days=90), today + one, "最近90天"), None
    # 最近 / 近期（歧义，需澄清）
    if re.search(r"最近|近期", question):
        chosen = answers.get("最近") or answers.get("近期")
        if chosen:
            n = int(chosen)
            return TimeRange(today - timedelta(days=n), today + one, f"最近{n}天"), None
        return None, ClarificationItem(
            key="最近",
            question="“最近”指多长时间？",
            options=[
                ClarificationOption("7", "最近7天"),
                ClarificationOption("30", "最近30天"),
                ClarificationOption("90", "最近90天"),
            ],
            default="7",
        )
    return None, None


# ---------- 指标 / 目标字段 ----------

_DIMENSION_GROUP_WORDS = {
    "city": ("城市",),
    "region": ("地区", "区域", "大区"),
    "category": ("品类", "类目", "商品类目"),
    "channel": ("渠道", "销售渠道"),
}
_DETAIL_TARGET_FIELDS = ("name", "phone", "department")


def _match_metric(question: str) -> dict:
    """返回 {触发别名: [命中的 metric 字段名列表]}。"""
    ql = question.lower()
    hits: dict[str, list[str]] = {}
    for f in FIELDS.values():
        if f.type != "metric":
            continue
        for a in sorted(f.aliases, key=len, reverse=True):
            if a.lower() in ql:
                hits.setdefault(a.lower(), []).append(f.name)
                break
    return hits


def _detect_intent(question: str) -> str:
    if re.search(r"排名|排行|名次|top|前\d|最高|最低|前几名", question, re.I):
        return "ranking"
    if re.search(r"占比|比例|分布|构成|份额|比重", question):
        return "ratio"
    if re.search(r"趋势|走势|变化|增长|每日|每天|按月|按天|逐日|逐月|按周", question):
        return "trend"
    if re.search(r"明细|列表|详情|清单|记录|查一下|查查|列出|都有哪些|哪些", question):
        return "detail"
    return "ranking"


def _detect_group_dimensions(question: str, intent: str) -> tuple[list[str], str]:
    """返回 (分组维度字段名列表, 时间粒度)。"""
    dims: list[str] = []
    granularity = "day"
    for name, words in _DIMENSION_GROUP_WORDS.items():
        for w in words:
            if re.search(rf"(按|各|分|每个|每|不同|的){w}", question) or re.search(
                rf"{w}(排名|排行|分布|占比|构成|明细|列表|对比)", question
            ):
                if name not in dims:
                    dims.append(name)
                break
    if any(w in question for w in ("每月", "按月", "逐月", "各月")):
        granularity = "month"
    if intent == "trend" and "order_date" not in dims:
        dims.append("order_date")
    return dims, granularity


def _detect_filters(question: str) -> list[Filter]:
    filters: list[Filter] = []
    for name in ("region", "city", "category", "channel"):
        f = FIELDS[name]
        for v in sorted(f.enum_values, key=len, reverse=True):
            if v in question:
                filters.append(Filter(field=name, value=v))
                break
    return filters


def _detect_sensitive(question: str, target: str | None, dims: list[str]) -> bool:
    if target and FIELDS.get(target) and FIELDS[target].sensitive:
        return True
    if any(FIELDS[d].sensitive for d in dims if d in FIELDS):
        return True
    # 敏感字段别名出现在问句中即视为敏感查询
    for name in ("salary", "phone"):
        f = FIELDS[name]
        if any(a.lower() in question.lower() for a in f.aliases):
            return True
    return False


def parse(question: str, answers: dict | None = None) -> ParseResult:
    """解析自然语言问句。

    answers 用于澄清后的二次解析，形如 {"销售额": "gmv", "最近": "7"}。
    """
    answers = {str(k).strip().lower(): v for k, v in (answers or {}).items()}
    q = question.strip()
    clarifications: list[ClarificationItem] = []

    # 1. 时间范围
    time_range, time_clarify = parse_time(q, answers)
    if time_clarify:
        clarifications.append(time_clarify)

    # 2. 指标（含歧义检测）
    metric_hits = _match_metric(q)
    amb_map = ambiguous_aliases()
    target = None
    aggregation = "none"
    target_label = ""
    for alias, names in metric_hits.items():
        if len(set(names)) > 1:
            chosen = answers.get(alias)
            if chosen and chosen in names:
                target, aggregation = chosen, FIELDS[chosen].aggregation
                target_label = _metric_label(alias, chosen)
                break
            clarifications.append(_metric_clarify(alias, names))
        elif target is None:
            target = names[0]
            aggregation = FIELDS[target].aggregation
            target_label = _metric_label(alias, target)
    if target is None and not any(c.key != "最近" for c in clarifications):
        # 未命中指标：默认 GMV，并在可解释性中标注
        target, aggregation = "gmv", FIELDS["gmv"].aggregation
        target_label = "销售额(GMV，默认口径)"

    # 3. 意图
    intent = _detect_intent(q)

    # 4. 分组维度
    dims, granularity = _detect_group_dimensions(q, intent)

    # 5. 过滤条件
    filters = _detect_filters(q)

    # 6. 员工信息类目标（如"查员工手机号/姓名/部门"），手机号/姓名/部门为明细目标
    for name in _DETAIL_TARGET_FIELDS:
        f = FIELDS[name]
        if any(a.lower() in q.lower() for a in f.aliases):
            if target in (None, "gmv"):
                target, aggregation = name, "none"
                target_label = f.aliases[0]
                intent = "detail"
            break

    sensitive = _detect_sensitive(q, target, dims)

    if clarifications:
        return ParseResult(clarifications=clarifications)

    # 排名/占比需要一个非时间维度；无则退回单值汇总
    if intent in ("ranking", "ratio") and not any(d != "order_date" for d in dims):
        intent = "metric"

    explanation = {
        "指标": target_label,
        "维度": [FIELDS[d].aliases[0] if d in FIELDS else d for d in dims],
        "过滤": [f"{FIELDS[f_.field].aliases[0]}={f_.value}" for f_ in filters],
        "时间范围": time_range.label if time_range else "不限",
        "图表意图": intent,
        "口径": target_label,
    }

    query = StructuredQuery(
        metric=target,
        metric_aggregation=aggregation,
        metric_label=target_label,
        dimensions=dims,
        filters=filters,
        time_range=time_range,
        intent=intent,
        limit=config.DEFAULT_LIMIT,
        sensitive=sensitive,
        time_granularity=granularity,
        explanation=explanation,
    )
    return ParseResult(query=query)


def _metric_label(alias: str, field_name: str) -> str:
    f = FIELDS[field_name]
    head = f.aliases[0]
    if alias and alias.lower() == head.lower():
        return head
    return f"{alias}({head})" if alias else head


def _metric_clarify(alias: str, field_names: list[str]) -> ClarificationItem:
    options = []
    for name in field_names:
        f = FIELDS[name]
        options.append(ClarificationOption(name, f.aliases[0], f.description))
    return ClarificationItem(
        key=alias,
        question=f"“{alias}”有歧义，您指的是？",
        options=options,
        default=field_names[0],
    )
