"""SQL 安全闸门 —— 亮点二：不可绕过的数据安全红线。

两道防线：
1. detect_write_intent：在自然语言层拦截写操作意图（删/改/建表等）。
2. validate_sql：对生成 SQL 强制校验——只读、表白名单、强制 LIMIT、禁注入特征；
   任一条不满足即拒绝执行，绝不回退为"试着执行"。
"""
from __future__ import annotations

import re

from .config import TABLE_WHITELIST

# 写操作意图关键词（自然语言层）
_WRITE_NL_PATTERNS = (
    "删除", "删掉", "删表", "清空", "插入", "新增", "修改", "更新",
    "建表", "创建表", "删库", "drop", "insert", "update", "delete",
    "truncate", "create", "alter", "grant", "revoke", "merge",
)

# SQL 写/DDL 关键词（SQL 层）
_WRITE_SQL_KEYWORDS = (
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE",
    "REPLACE", "GRANT", "REVOKE", "MERGE", "EXEC", "EXECUTE", "ATTACH",
    "DETACH", "VACUUM", "PRAGMA", "CALL",
)

# 注入特征
_INJECTION_PATTERNS = (
    r"--", r"/\*", r"\*/", r"#", r"UNION", r"INTO\s+OUTFILE",
    r"LOAD_FILE", r"SLEEP\s*\(|\bSLEEP\b", r"BENCHMARK", r"xp_",
    r"INFORMATION_SCHEMA", r"SELECT\s+.*\s+INTO\s",
)


def detect_write_intent(question: str) -> str | None:
    """自然语言层写操作意图检测，命中返回拒绝原因，否则返回 None。"""
    ql = question.lower()
    for kw in _WRITE_NL_PATTERNS:
        if kw.lower() in ql:
            return f"检测到写操作/越权意图（关键词：{kw}），系统只读，已拦截"
    return None


def _extract_tables(sql_upper: str) -> set[str]:
    tables: set[str] = set()
    for m in re.finditer(r"\b(?:FROM|JOIN)\s+([a-zA-Z_][a-zA-Z0-9_]*)", sql_upper):
        tables.add(m.group(1).lower())
    return tables


def validate_sql(
    sql: str,
    params: list | None = None,
    whitelist: set[str] | None = None,
) -> tuple[bool, str]:
    """校验 SQL。返回 (是否放行, 拒绝原因)。"""
    whitelist = whitelist or TABLE_WHITELIST
    s = sql.strip()

    # 1. 单条语句：内部不允许出现分号（多条语句/注入）
    body = s[:-1] if s.endswith(";") else s
    if ";" in body:
        return False, "拒绝：检测到多语句（分号），禁止一次执行多条 SQL"

    upper = body.upper()

    # 2. 只读：禁写操作与 DDL
    for kw in _WRITE_SQL_KEYWORDS:
        if re.search(rf"\b{kw}\b", upper):
            return False, f"拒绝：包含写操作/DDL 关键词 {kw}，系统只读"

    # 3. 表白名单
    tables = _extract_tables(upper)
    if not tables:
        return False, "拒绝：未识别到 FROM 表"
    for t in tables:
        if t not in whitelist:
            return False, f"拒绝：表 {t} 不在白名单内"

    # 4. 注入特征
    for pat in _INJECTION_PATTERNS:
        if re.search(pat, upper):
            return False, "拒绝：检测到 SQL 注入特征，已拦截"

    # 5. 强制 LIMIT
    if not re.search(r"\bLIMIT\s+\d+\b", upper):
        return False, "拒绝：缺少 LIMIT，强制限制返回行数"

    # 6. 参数类型校验（参数化查询值不得为非常量）
    if params is not None:
        for p in params:
            if not isinstance(p, (str, int, float)):
                return False, "拒绝：参数包含非法类型"

    return True, ""


def enforce_limit(sql: str, limit: int) -> str:
    """给 SQL 补上 LIMIT（供生成器兜底使用，闸门本身仍严格要求 LIMIT）。"""
    if re.search(r"\bLIMIT\s+\d+\b", sql, re.I):
        return sql
    return sql.rstrip().rstrip(";") + f" LIMIT {limit}"
