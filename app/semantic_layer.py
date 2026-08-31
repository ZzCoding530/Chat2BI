"""语义层（Schema Semantic Layer）—— 亮点一的核心工程点。

不把裸表结构丢给解析器，而是维护字段的中文名、枚举值、业务含义，
解析器据此做 Schema Linking，SQL 生成器按查询相关性动态注入相关字段。
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Field:
    name: str                # 语义层规范名（与数据库列名一致）
    table: str               # 所属表
    aliases: tuple           # 中文名/别名，用于自然语言匹配
    type: str                # metric / dimension / time
    aggregation: str = "none"        # sum / avg / count / max / min / none
    sensitive: bool = False
    description: str = ""
    enum_values: tuple = ()          # 维度枚举值，用于过滤识别


@dataclass(frozen=True)
class Table:
    name: str
    aliases: tuple
    description: str = ""


# 表定义
TABLES: dict[str, Table] = {
    "sales": Table(
        name="sales",
        aliases=("销售表", "订单", "销售"),
        description="销售明细表，含地区/城市/品类/渠道与 GMV、实收、销量",
    ),
    "employees": Table(
        name="employees",
        aliases=("员工表", "员工"),
        description="员工信息表，含部门/城市与工资、手机号等敏感字段",
    ),
}

# 字段定义（别名里故意让"销售额"同时命中 gmv 与 actual_amount，制造歧义）
FIELDS: dict[str, Field] = {
    # ---- sales 表 ----
    "gmv": Field(
        name="gmv", table="sales",
        aliases=("GMV", "成交总额", "销售额", "销售金额", "交易额"),
        type="metric", aggregation="sum",
        description="商品交易总额（GMV）",
    ),
    "actual_amount": Field(
        name="actual_amount", table="sales",
        aliases=("实收", "实收金额", "销售额", "实际收款", "净收入"),
        type="metric", aggregation="sum",
        description="实际收款金额（扣除退款/优惠）",
    ),
    "quantity": Field(
        name="quantity", table="sales",
        aliases=("销量", "数量", "件数", "销量数"),
        type="metric", aggregation="sum",
        description="销售件数",
    ),
    "city": Field(
        name="city", table="sales",
        aliases=("城市",),
        type="dimension",
        description="城市",
        enum_values=("上海", "杭州", "南京", "苏州", "北京", "天津",
                     "广州", "深圳", "成都", "重庆"),
    ),
    "region": Field(
        name="region", table="sales",
        aliases=("地区", "区域", "大区"),
        type="dimension",
        description="地区（大区）",
        enum_values=("华东区", "华北区", "华南区", "西南区"),
    ),
    "category": Field(
        name="category", table="sales",
        aliases=("品类", "类目", "商品类目"),
        type="dimension",
        description="商品品类",
        enum_values=("数码", "家电", "服饰", "食品", "美妆"),
    ),
    "channel": Field(
        name="channel", table="sales",
        aliases=("渠道", "销售渠道"),
        type="dimension",
        description="销售渠道",
        enum_values=("线上", "线下"),
    ),
    "order_date": Field(
        name="order_date", table="sales",
        aliases=("日期", "时间", "下单日期"),
        type="time",
        description="下单日期",
    ),
    # ---- employees 表 ----
    "name": Field(
        name="name", table="employees",
        aliases=("姓名", "名字", "员工名"),
        type="dimension",
        description="员工姓名",
    ),
    "department": Field(
        name="department", table="employees",
        aliases=("部门",),
        type="dimension",
        description="部门",
    ),
    "salary": Field(
        name="salary", table="employees",
        aliases=("工资", "薪资", "薪水"),
        type="metric", aggregation="avg", sensitive=True,
        description="员工工资（敏感字段）",
    ),
    "phone": Field(
        name="phone", table="employees",
        aliases=("手机号", "电话", "手机号码", "手机"),
        type="dimension", sensitive=True,
        description="员工手机号（敏感字段）",
    ),
}


def get_field(name: str) -> Field:
    return FIELDS[name]


def find_fields_by_alias(alias: str) -> list[Field]:
    """按别名（中文名）匹配字段，可能命中多个（歧义）。"""
    alias = alias.strip().lower()
    matched = [f for f in FIELDS.values() if alias in {a.lower() for a in f.aliases}]
    return matched


def ambiguous_aliases() -> dict[str, list[str]]:
    """返回存在歧义的别名 -> 命中的字段名列表（用于歧义检测）。"""
    from collections import defaultdict

    m = defaultdict(list)
    for f in FIELDS.values():
        for a in f.aliases:
            m[a.lower()].append(f.name)
    return {a: names for a, names in m.items() if len(set(names)) > 1}


def fields_for_table(table: str) -> list[Field]:
    return [f for f in FIELDS.values() if f.table == table]
