"""语义层测试（亮点一）。"""
from __future__ import annotations

from app.semantic_layer import (
    FIELDS,
    ambiguous_aliases,
    find_fields_by_alias,
    get_field,
)


def test_ambiguous_alias_sales_amount():
    """"销售额"应同时命中 GMV 与实收，构成歧义。"""
    amb = ambiguous_aliases()
    assert "销售额" in amb
    assert set(amb["销售额"]) == {"gmv", "actual_amount"}


def test_find_fields_by_alias_gmv():
    fields = find_fields_by_alias("GMV")
    assert [f.name for f in fields] == ["gmv"]


def test_find_fields_by_alias_ambiguous():
    fields = find_fields_by_alias("销售额")
    assert {f.name for f in fields} == {"gmv", "actual_amount"}


def test_sensitive_fields_marked():
    assert FIELDS["salary"].sensitive is True
    assert FIELDS["phone"].sensitive is True
    assert FIELDS["gmv"].sensitive is False


def test_enum_values_present():
    assert "华东区" in FIELDS["region"].enum_values
    assert "上海" in FIELDS["city"].enum_values
    assert "数码" in FIELDS["category"].enum_values
    assert "线上" in FIELDS["channel"].enum_values


def test_get_field():
    assert get_field("gmv").table == "sales"
    assert get_field("salary").table == "employees"
