#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DuckDB 查询执行器：只读连接、线程互斥、超时中断、结果序列化。"""
from __future__ import annotations

import datetime as dt
import threading
import time
from decimal import Decimal
from typing import Any

import duckdb

from .config import settings


class QueryTimeout(Exception):
    pass


class QueryFailed(Exception):
    pass


def _jsonable(v: Any) -> Any:
    if v is None:
        return None
    if isinstance(v, (dt.datetime, dt.date, dt.time)):
        return v.isoformat(sep=" ") if isinstance(v, dt.datetime) else v.isoformat()
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (bytes, bytearray)):
        return v.decode("utf-8", "ignore")
    if isinstance(v, float):
        if v != v or v in (float("inf"), float("-inf")):
            return None
        return round(v, 4)
    return v


class Database:
    def __init__(self, path: str | None = None):
        self.path = path or settings.DB_PATH
        self._lock = threading.Lock()
        self.con = duckdb.connect(self.path, read_only=True)

    # ------------------------------------------------------------------
    def execute(self, sql: str, timeout: int | None = None) -> dict:
        timeout = timeout or settings.QUERY_TIMEOUT
        box: dict = {}

        def _run() -> None:
            t0 = time.perf_counter()
            try:
                cur = self.con.execute(sql)
                cols = [d[0] for d in (cur.description or [])]
                rows = cur.fetchall() if cols else []
                box["ok"] = True
                box["columns"] = cols
                box["rows"] = [[_jsonable(v) for v in r] for r in rows]
                box["row_count"] = len(rows)
                box["elapsed_ms"] = int((time.perf_counter() - t0) * 1000)
            except Exception as exc:  # noqa: BLE001
                box["ok"] = False
                box["error"] = f"{type(exc).__name__}: {exc}"

        with self._lock:
            th = threading.Thread(target=_run, daemon=True)
            th.start()
            th.join(timeout)
            if th.is_alive():
                try:
                    self.con.interrupt()
                except Exception:
                    pass
                th.join(2)
                raise QueryTimeout(f"查询超过 {timeout} 秒未返回，已中断")

        if not box.get("ok"):
            raise QueryFailed(box.get("error", "未知错误"))
        return box

    # ------------------------------------------------------------------
    def overview(self) -> dict:
        """首页数据概览。内置电商库返回经营指标；自定义数据集退化为行数/表数。"""
        if getattr(self, "_overview", None):
            return self._overview  # type: ignore[attr-defined]
        # 只统计物理表，避免把视图（v_sales / v_daily）重复计入行数
        names = {r[0].lower() for r in self.con.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_type = 'BASE TABLE'").fetchall()}
        total = 0
        for n in names:
            try:
                total += int(self.con.execute(f'SELECT COUNT(*) FROM "{n}"').fetchone()[0])
            except Exception:
                pass
        out = {"tables": len(names), "total_rows": total, "gmv": None,
               "paid_orders": None, "buyers": None, "aov": None, "date_range": None}
        if "orders" in names:
            try:
                row = self.con.execute("""
                    SELECT ROUND(SUM(amount), 2) AS gmv, COUNT(*) AS paid_orders,
                           COUNT(DISTINCT user_id) AS buyers,
                           ROUND(SUM(amount) / NULLIF(COUNT(*), 0), 2) AS aov
                    FROM orders WHERE status = '已完成'
                """).fetchone()
                out.update({"gmv": float(row[0]), "paid_orders": int(row[1]),
                            "buyers": int(row[2]), "aov": float(row[3]),
                            "date_range": ["2024-01-01", "2024-12-31"]})
            except Exception:
                pass
        self._overview = out
        return out

    def close(self) -> None:
        try:
            self.con.close()
        except Exception:
            pass


_db: Database | None = None


def get_db() -> Database:
    global _db
    if _db is None:
        _db = Database()
    return _db
