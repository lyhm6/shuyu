#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Token 用量监控：进程内的轻量账本（重启即清零）。

只记录「每轮问答结束时」agent 汇总的 usage，不改动模型调用路径。
接口 `GET /api/usage` 输出累计 / 今日 / 最近记录，供前端监控面板读取。
"""
from __future__ import annotations

import threading
import time
from collections import deque


class UsageMonitor:
    """线程安全：SSE 生成器在工作线程里运行，记录时加锁。"""

    def __init__(self, recent_limit: int = 30) -> None:
        self._lock = threading.Lock()
        self.started_at = time.time()
        self._recent: deque[dict] = deque(maxlen=recent_limit)
        self._totals = self._blank()
        self._daily: dict[str, dict] = {}

    @staticmethod
    def _blank() -> dict:
        return {"turns": 0, "calls": 0, "prompt_tokens": 0,
                "completion_tokens": 0, "total_tokens": 0,
                "cache_hit_tokens": 0, "cache_miss_tokens": 0,
                "total_ms": 0}

    def record(self, question: str, usage: dict | None, total_ms: int = 0,
               model: str = "") -> None:
        u = usage or {}
        prompt = int(u.get("prompt_tokens") or 0)
        completion = int(u.get("completion_tokens") or 0)
        total = int(u.get("total_tokens") or (prompt + completion))
        hit = int(u.get("cache_hit_tokens") or 0)
        miss = int(u.get("cache_miss_tokens") or 0)
        calls = int(u.get("calls") or 0)
        elapsed = int(total_ms or 0)
        now = time.time()
        day = time.strftime("%Y-%m-%d", time.localtime(now))
        with self._lock:
            day_bucket = self._daily.setdefault(day, self._blank())
            for b in (self._totals, day_bucket):
                b["turns"] += 1
                b["calls"] += calls
                b["prompt_tokens"] += prompt
                b["completion_tokens"] += completion
                b["total_tokens"] += total
                b["cache_hit_tokens"] += hit
                b["cache_miss_tokens"] += miss
                b["total_ms"] += elapsed
            self._recent.appendleft({
                "ts": int(now),
                "question": (question or "")[:120],
                "prompt_tokens": prompt,
                "completion_tokens": completion,
                "cache_hit_tokens": hit,
                "cache_miss_tokens": miss,
                "total_tokens": total,
                "calls": calls,
                "total_ms": elapsed,
                "model": model,
            })

    def snapshot(self) -> dict:
        with self._lock:
            day = time.strftime("%Y-%m-%d")
            today = dict(self._daily.get(day) or self._blank())
            return {
                "started_at": int(self.started_at),
                "now": int(time.time()),
                "totals": dict(self._totals),
                "today": {"date": day, **today},
                "cache_hit_rate": cache_hit_rate(self._totals),
                "daily": [{"date": d, **v} for d, v in sorted(self._daily.items())],
                "recent": list(self._recent),
            }


def cache_hit_rate(stats: dict) -> float:
    """缓存命中率（%）= 缓存读取 /（缓存读取 + 未缓存输入）。"""
    hit = int(stats.get("cache_hit_tokens") or 0)
    miss = int(stats.get("cache_miss_tokens") or 0)
    denom = hit + miss
    return round(hit * 100.0 / denom, 1) if denom else 0.0


# 进程级单例（与 SESSIONS 一样，容器重启后清零）
MONITOR = UsageMonitor()
