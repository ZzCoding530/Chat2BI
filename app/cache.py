"""查询缓存：语义归一化后的相同查询命中缓存直接返回，标注"来自缓存"（5.4）。"""
from __future__ import annotations

import time

from .config import CACHE_TTL_SECONDS


class TTLCache:
    def __init__(self, ttl: int = CACHE_TTL_SECONDS):
        self.ttl = ttl
        self._data: dict[str, tuple[dict, float]] = {}

    def get(self, key: str):
        item = self._data.get(key)
        if item is None:
            return None
        value, expire_at = item
        if time.monotonic() > expire_at:
            del self._data[key]
            return None
        return value

    def set(self, key: str, value: dict) -> None:
        self._data[key] = (value, time.monotonic() + self.ttl)

    def clear(self) -> None:
        self._data.clear()

    def __len__(self) -> int:
        return len(self._data)


def cache_key(question: str, answers: dict | None) -> str:
    """语义归一化：问句去空白 + 排序后的澄清答案。"""
    q = " ".join(question.split())
    ans = "|".join(f"{k}={answers[k]}" for k in sorted(answers or {}))
    return f"{q}::{ans}"
