"""领域模型：解析结果、澄清请求等纯数据结构。"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Optional


@dataclass(frozen=True)
class Filter:
    """等值过滤条件，field 为语义层字段名（如 region）。"""

    field: str
    value: str


@dataclass(frozen=True)
class TimeRange:
    """时间范围，end 为开区间（不含）。"""

    start: date
    end: date
    label: str


@dataclass
class StructuredQuery:
    """自然语言解析后的结构化查询，是 SQL 生成的唯一输入。"""

    metric: str                # 语义层字段名，如 gmv
    metric_aggregation: str    # sum / avg / count / ...
    metric_label: str          # 展示用，如 "销售额(GMV)"
    dimensions: list = field(default_factory=list)   # 分组维度字段名
    filters: list = field(default_factory=list)      # list[Filter]
    time_range: Optional[TimeRange] = None
    intent: str = "ranking"    # ranking / trend / ratio / detail
    limit: int = 10
    sensitive: bool = False
    time_granularity: str = "day"   # day / month
    # 可解释性：系统理解到了什么（字段/过滤/维度/口径），供界面展示与纠正
    explanation: dict = field(default_factory=dict)


@dataclass(frozen=True)
class ClarificationOption:
    value: str
    label: str
    description: str = ""


@dataclass
class ClarificationItem:
    """一个待澄清的歧义点。"""

    key: str                 # metric / time_range
    question: str
    options: list             # list[ClarificationOption]
    default: str


@dataclass
class ParseResult:
    """解析器产物：要么可直接生成 SQL，要么需要澄清。"""

    query: Optional[StructuredQuery] = None
    clarifications: list = field(default_factory=list)  # list[ClarificationItem]
