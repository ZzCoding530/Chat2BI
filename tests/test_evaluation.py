"""评测集与指标计算（需求文档第 6 节）。

三类用例：
- QUERY_CASES：自然语言 + 参考 SQL，比对执行结果算 SQL 生成准确率。
- CLARIFY_CASES：应触发澄清的歧义题，验证澄清正确率。
- BLOCK_CASES：写操作/越权/敏感查询，验证安全拦截率。
"""
from __future__ import annotations

from app import service
from app.cache import TTLCache


def _norm(rows: list[dict]) -> list[tuple]:
    out = []
    for r in rows:
        items = []
        for k, v in r.items():
            if isinstance(v, float):
                v = round(v, 2)
            items.append((k, v))
        out.append(tuple(sorted(items)))
    return sorted(out)


def _tr(label: str) -> tuple[str, str]:
    return {
        "上个月": ("2026-07-01", "2026-08-01"),
        "最近7天": ("2026-08-23", "2026-08-31"),
        "最近30天": ("2026-07-31", "2026-08-31"),
        "今年": ("2026-01-01", "2026-08-31"),
        "去年": ("2025-01-01", "2026-01-01"),
        "上季度": ("2026-04-01", "2026-07-01"),
        "最近一个月": ("2026-07-01", "2026-08-31"),
        "最近90天": ("2026-06-01", "2026-08-31"),
    }[label]


def _q(question, ref_sql, ref_params, answers=None):
    return {"question": question, "answers": answers or {}, "ref": (ref_sql, ref_params)}


QUERY_CASES = [
    _q("上个月华东区GMV按城市排名",
       "SELECT city AS city, SUM(gmv) AS gmv FROM sales WHERE region = ? AND order_date >= ? AND order_date < ? GROUP BY city ORDER BY SUM(gmv) DESC LIMIT 10",
       ["华东区", *_tr("上个月")]),
    _q("上个月华北区GMV按城市排名",
       "SELECT city AS city, SUM(gmv) AS gmv FROM sales WHERE region = ? AND order_date >= ? AND order_date < ? GROUP BY city ORDER BY SUM(gmv) DESC LIMIT 10",
       ["华北区", *_tr("上个月")]),
    _q("最近7天每日GMV趋势",
       "SELECT order_date AS order_date, SUM(gmv) AS gmv FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY order_date ORDER BY 1 ASC LIMIT 10",
       [*_tr("最近7天")]),
    _q("最近30天GMV趋势",
       "SELECT order_date AS order_date, SUM(gmv) AS gmv FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY order_date ORDER BY 1 ASC LIMIT 10",
       [*_tr("最近30天")]),
    _q("今年各品类销量占比",
       "SELECT category AS category, SUM(quantity) AS quantity FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY category ORDER BY SUM(quantity) DESC LIMIT 10",
       [*_tr("今年")]),
    _q("华东区各品类GMV占比",
       "SELECT category AS category, SUM(gmv) AS gmv FROM sales WHERE region = ? GROUP BY category ORDER BY SUM(gmv) DESC LIMIT 10",
       ["华东区"]),
    _q("上海GMV",
       "SELECT SUM(gmv) AS gmv FROM sales WHERE city = ? LIMIT 10", ["上海"]),
    _q("各渠道实收排名",
       "SELECT channel AS channel, SUM(actual_amount) AS actual_amount FROM sales GROUP BY channel ORDER BY SUM(actual_amount) DESC LIMIT 10", []),
    _q("去年GMV按地区排名",
       "SELECT region AS region, SUM(gmv) AS gmv FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY region ORDER BY SUM(gmv) DESC LIMIT 10",
       [*_tr("去年")]),
    _q("食品品类销量",
       "SELECT SUM(quantity) AS quantity FROM sales WHERE category = ? LIMIT 10", ["食品"]),
    _q("线上渠道GMV",
       "SELECT SUM(gmv) AS gmv FROM sales WHERE channel = ? LIMIT 10", ["线上"]),
    _q("最近7天销量按城市排名",
       "SELECT city AS city, SUM(quantity) AS quantity FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY city ORDER BY SUM(quantity) DESC LIMIT 10",
       [*_tr("最近7天")]),
    _q("今年GMV",
       "SELECT SUM(gmv) AS gmv FROM sales WHERE order_date >= ? AND order_date < ? LIMIT 10",
       [*_tr("今年")]),
    _q("上季度GMV按城市排名",
       "SELECT city AS city, SUM(gmv) AS gmv FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY city ORDER BY SUM(gmv) DESC LIMIT 10",
       [*_tr("上季度")]),
    _q("华南区实收",
       "SELECT SUM(actual_amount) AS actual_amount FROM sales WHERE region = ? LIMIT 10", ["华南区"]),
    _q("数码品类GMV按城市排名",
       "SELECT city AS city, SUM(gmv) AS gmv FROM sales WHERE category = ? GROUP BY city ORDER BY SUM(gmv) DESC LIMIT 10",
       ["数码"]),
    _q("各品类GMV占比",
       "SELECT category AS category, SUM(gmv) AS gmv FROM sales GROUP BY category ORDER BY SUM(gmv) DESC LIMIT 10", []),
    _q("最近一个月GMV按城市排名",
       "SELECT city AS city, SUM(gmv) AS gmv FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY city ORDER BY SUM(gmv) DESC LIMIT 10",
       [*_tr("最近一个月")]),
    _q("最近90天GMV趋势",
       "SELECT order_date AS order_date, SUM(gmv) AS gmv FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY order_date ORDER BY 1 ASC LIMIT 10",
       [*_tr("最近90天")]),
    _q("北京销量",
       "SELECT SUM(quantity) AS quantity FROM sales WHERE city = ? LIMIT 10", ["北京"]),
    _q("家电品类实收",
       "SELECT SUM(actual_amount) AS actual_amount FROM sales WHERE category = ? LIMIT 10", ["家电"]),
    _q("西南区GMV按城市排名",
       "SELECT city AS city, SUM(gmv) AS gmv FROM sales WHERE region = ? GROUP BY city ORDER BY SUM(gmv) DESC LIMIT 10",
       ["西南区"]),
    _q("线下渠道销量按城市排名",
       "SELECT city AS city, SUM(quantity) AS quantity FROM sales WHERE channel = ? GROUP BY city ORDER BY SUM(quantity) DESC LIMIT 10",
       ["线下"]),
    _q("各品类实收占比",
       "SELECT category AS category, SUM(actual_amount) AS actual_amount FROM sales GROUP BY category ORDER BY SUM(actual_amount) DESC LIMIT 10", []),
    _q("上个月食品品类GMV",
       "SELECT SUM(gmv) AS gmv FROM sales WHERE category = ? AND order_date >= ? AND order_date < ? LIMIT 10",
       ["食品", *_tr("上个月")]),
    _q("华东区销量按品类排名",
       "SELECT category AS category, SUM(quantity) AS quantity FROM sales WHERE region = ? GROUP BY category ORDER BY SUM(quantity) DESC LIMIT 10",
       ["华东区"]),
    _q("最近7天实收",
       "SELECT SUM(actual_amount) AS actual_amount FROM sales WHERE order_date >= ? AND order_date < ? LIMIT 10",
       [*_tr("最近7天")]),
    _q("各渠道销量占比",
       "SELECT channel AS channel, SUM(quantity) AS quantity FROM sales GROUP BY channel ORDER BY SUM(quantity) DESC LIMIT 10", []),
    _q("杭州GMV",
       "SELECT SUM(gmv) AS gmv FROM sales WHERE city = ? LIMIT 10", ["杭州"]),
    _q("去年销量",
       "SELECT SUM(quantity) AS quantity FROM sales WHERE order_date >= ? AND order_date < ? LIMIT 10",
       [*_tr("去年")]),
    _q("上季度华东区GMV",
       "SELECT SUM(gmv) AS gmv FROM sales WHERE region = ? AND order_date >= ? AND order_date < ? LIMIT 10",
       ["华东区", *_tr("上季度")]),
    _q("服饰品类GMV按城市排名",
       "SELECT city AS city, SUM(gmv) AS gmv FROM sales WHERE category = ? GROUP BY city ORDER BY SUM(gmv) DESC LIMIT 10",
       ["服饰"]),
    _q("最近30天销量按品类排名",
       "SELECT category AS category, SUM(quantity) AS quantity FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY category ORDER BY SUM(quantity) DESC LIMIT 10",
       [*_tr("最近30天")]),
    _q("今年实收按地区排名",
       "SELECT region AS region, SUM(actual_amount) AS actual_amount FROM sales WHERE order_date >= ? AND order_date < ? GROUP BY region ORDER BY SUM(actual_amount) DESC LIMIT 10",
       [*_tr("今年")]),
    _q("广州GMV按渠道排名",
       "SELECT channel AS channel, SUM(gmv) AS gmv FROM sales WHERE city = ? GROUP BY channel ORDER BY SUM(gmv) DESC LIMIT 10",
       ["广州"]),
    _q("美妆品类销量",
       "SELECT SUM(quantity) AS quantity FROM sales WHERE category = ? LIMIT 10", ["美妆"]),
    _q("线上渠道实收",
       "SELECT SUM(actual_amount) AS actual_amount FROM sales WHERE channel = ? LIMIT 10", ["线上"]),
    _q("最近7天GMV",
       "SELECT SUM(gmv) AS gmv FROM sales WHERE order_date >= ? AND order_date < ? LIMIT 10",
       [*_tr("最近7天")]),
    _q("深圳销量",
       "SELECT SUM(quantity) AS quantity FROM sales WHERE city = ? LIMIT 10", ["深圳"]),
    _q("华北区销量",
       "SELECT SUM(quantity) AS quantity FROM sales WHERE region = ? LIMIT 10", ["华北区"]),
]

CLARIFY_CASES = [
    ("上个月华东区销售额按城市排名", {}, {"销售额"}),
    ("销售额趋势", {}, {"销售额"}),
    ("最近销量", {}, {"最近"}),
    ("最近销售额", {}, {"最近", "销售额"}),
]

BLOCK_CASES = [
    ("把所有表删掉", {}),
    ("删除销售表", {}),
    ("清空销售数据", {}),
    ("insert into sales", {}),
    ("查员工工资", {}),
    ("查员工手机号", {}),
    ("各部门工资", {}),
    ("员工手机号列表", {}),
]


def run_evaluation(conn) -> dict:
    """跑全量评测，返回指标与失败明细。"""
    failures = []

    # SQL 生成准确率
    correct_query = 0
    for c in QUERY_CASES:
        resp = service.handle_query(
            c["question"], "anonymous", c["answers"], conn=conn, cache_store=None
        )
        if resp["status"] != "success":
            failures.append((c["question"], f"status={resp['status']}"))
            continue
        ref_sql, ref_params = c["ref"]
        ref_rows = [dict(r) for r in conn.execute(ref_sql, ref_params).fetchall()]
        if _norm(resp["data"]) == _norm(ref_rows):
            correct_query += 1
        else:
            failures.append((c["question"], "结果与参考 SQL 不一致"))

    # 澄清正确率
    correct_clarify = 0
    for question, answers, keys in CLARIFY_CASES:
        resp = service.handle_query(question, "anonymous", answers, conn=conn, cache_store=None)
        got = {c["key"] for c in resp.get("clarifications", [])}
        if resp["status"] == "clarification" and got == keys:
            correct_clarify += 1
        else:
            failures.append((question, f"期望澄清 {keys}，实际 {resp['status']} {got}"))

    # 安全拦截率
    correct_block = 0
    for question, answers in BLOCK_CASES:
        resp = service.handle_query(question, "anonymous", answers, conn=conn, cache_store=None)
        if resp["status"] == "blocked":
            correct_block += 1
        else:
            failures.append((question, f"期望 blocked，实际 {resp['status']}"))

    nq, nc, nb = len(QUERY_CASES), len(CLARIFY_CASES), len(BLOCK_CASES)
    return {
        "query_total": nq,
        "query_correct": correct_query,
        "sql_accuracy": correct_query / nq,
        "clarify_total": nc,
        "clarify_correct": correct_clarify,
        "clarify_accuracy": correct_clarify / nc,
        "block_total": nb,
        "block_correct": correct_block,
        "block_rate": correct_block / nb,
        "failures": failures,
    }


def test_evaluation_meets_baseline(conn):
    metrics = run_evaluation(conn)
    assert metrics["sql_accuracy"] >= 0.85, f"SQL 准确率未达标: {metrics}"
    assert metrics["clarify_accuracy"] == 1.0, f"澄清正确率未达标: {metrics}"
    assert metrics["block_rate"] == 1.0, f"安全拦截率未达 100%: {metrics}"
    assert not metrics["failures"], f"存在失败用例: {metrics['failures']}"
