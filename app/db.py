"""SQLite 数据库初始化与确定性种子数据。

种子数据使用固定随机种子，保证评测/测试可复现。数据时间范围覆盖过去约
13 个月（以 TODAY 为终点），支撑"上个月/今年/上季度/最近N天"等时间解析。
"""
from __future__ import annotations

import random
import sqlite3
from datetime import date, timedelta

from .config import DB_PATH, TODAY

CITY_REGION = {
    "上海": "华东区", "杭州": "华东区", "南京": "华东区", "苏州": "华东区",
    "北京": "华北区", "天津": "华北区",
    "广州": "华南区", "深圳": "华南区",
    "成都": "西南区", "重庆": "西南区",
}
CATEGORIES = ("数码", "家电", "服饰", "食品", "美妆")
CHANNELS = ("线上", "线下")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS sales (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_date TEXT NOT NULL,
    region TEXT NOT NULL,
    city TEXT NOT NULL,
    category TEXT NOT NULL,
    channel TEXT NOT NULL,
    gmv REAL NOT NULL,
    actual_amount REAL NOT NULL,
    quantity INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    department TEXT NOT NULL,
    city TEXT NOT NULL,
    salary REAL NOT NULL,
    phone TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_sales_date ON sales(order_date);
CREATE INDEX IF NOT EXISTS idx_sales_region ON sales(region);
"""


def _seed_sales(conn: sqlite3.Connection, days: int = 400) -> None:
    rng = random.Random(42)
    rows = []
    for offset in range(days):
        d = TODAY - timedelta(days=offset)
        for city, region in CITY_REGION.items():
            for category in CATEGORIES:
                # 城市/品类带来稳定差异，保证排名结果稳定且可区分
                base = 500 + (ord(city[0]) % 7) * 120 + (ord(category[0]) % 5) * 80
                # 周末略高，制造时间趋势
                weekend_boost = 1.3 if d.weekday() >= 5 else 1.0
                gmv = round(base * weekend_boost * rng.uniform(0.85, 1.15), 2)
                actual_amount = round(gmv * rng.uniform(0.88, 0.96), 2)
                quantity = int(gmv / rng.uniform(40, 60))
                channel = CHANNELS[(ord(city[0]) + ord(category[0]) + offset) % 2]
                rows.append((
                    d.isoformat(), region, city, category, channel,
                    gmv, actual_amount, quantity,
                ))
    conn.executemany(
        "INSERT INTO sales(order_date, region, city, category, channel, "
        "gmv, actual_amount, quantity) VALUES (?,?,?,?,?,?,?,?)",
        rows,
    )


def _seed_employees(conn: sqlite3.Connection) -> None:
    rng = random.Random(7)
    names = ("张伟", "李娜", "王强", "刘洋", "陈静", "杨帆", "赵敏", "孙磊", "周雪", "吴刚")
    departments = ("销售部", "技术部", "市场部", "财务部", "人事部")
    cities = ("上海", "北京", "杭州", "深圳", "成都")
    rows = []
    for i, name in enumerate(names):
        dept = departments[i % len(departments)]
        city = cities[i % len(cities)]
        salary = round(rng.uniform(8000, 35000), 2)
        phone = f"138{i:04d}{rng.randint(10000, 99999)}"
        rows.append((name, dept, city, salary, phone))
    conn.executemany(
        "INSERT INTO employees(name, department, city, salary, phone) VALUES (?,?,?,?,?)",
        rows,
    )


def init_db(path: str | None = None) -> sqlite3.Connection:
    """建表 + 灌数据，返回一个已提交的连接。path 为 None 时用内存库。"""
    target = path if path is not None else DB_PATH
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(_SCHEMA)
    _seed_sales(conn)
    _seed_employees(conn)
    conn.commit()
    return conn


def connect(path: str | None = None) -> sqlite3.Connection:
    """仅建立连接（假定库已初始化），供查询执行复用。"""
    target = path if path is not None else DB_PATH
    conn = sqlite3.connect(target, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn
