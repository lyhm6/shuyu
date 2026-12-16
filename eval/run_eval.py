#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""「数语」评测脚本：Execution Accuracy（执行结果一致）基准测试。

流程
----
1. 读取 eval/benchmark.jsonl 中的中文问题与 gold SQL；
2. 调用智能体 HTTP 接口 POST /api/chat，解析 SSE 事件，拿到 agent SQL 与结果集；
3. 在本地 DuckDB 执行 gold SQL，与智能体结果集做「列顺序无关」的多重集比较；
4. 逐条写入 eval/eval_detail.csv，并汇总 eval/eval_summary.json。

用法
----
    ../.venv/bin/python eval/run_eval.py
    ../.venv/bin/python eval/run_eval.py --limit 3
    ../.venv/bin/python eval/run_eval.py --base-url http://127.0.0.1:8848 --force

说明
----
* 每条问题前会重置 session_id=eval 的会话，避免多轮历史互相污染；
* 结果集优先取 SSE 的 result 事件；若事件缺失则回退到本地执行 agent SQL；
* 已存在的同 id、同问题结果默认跳过，方便断点续跑；--force 可强制重跑；
* 文件不读取、不写入任何 API Key。
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import math
import os
import statistics
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections import Counter
from decimal import Decimal
from pathlib import Path
from typing import Any

import duckdb

ROOT = Path(__file__).resolve().parent.parent
BENCH_PATH = ROOT / "eval" / "benchmark.jsonl"
DETAIL_PATH = ROOT / "eval" / "eval_detail.csv"
SUMMARY_PATH = ROOT / "eval" / "eval_summary.json"
DB_PATH = ROOT / "shuyu.duckdb"

DEFAULT_BASE_URL = "http://127.0.0.1:8848"
SESSION_ID = "eval"
CSV_FIELDS = ["id", "q", "correct", "partial", "agent_sql", "gold_sql", "error", "latency_ms"]
TYPE_ORDER = ["trend", "ranking", "comparison", "ratio", "distribution", "detail", "multi-table", "window"]
DIFF_ORDER = ["easy", "medium", "hard"]


# --------------------------------------------------------------------------- #
# HTTP / SSE
# --------------------------------------------------------------------------- #
class EvalError(RuntimeError):
    pass


def http_get_json(url: str, timeout: float = 5.0) -> dict:
    req = urllib.request.Request(url, method="GET", headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", "replace")
    return json.loads(raw)


def http_post(url: str, body: dict | None, timeout: float = 30.0) -> None:
    data = b"" if body is None else json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        resp.read()


def reset_session(base_url: str) -> None:
    """重置评测会话；接口不存在时静默忽略。"""
    try:
        http_post(f"{base_url}/api/session/{SESSION_ID}/reset", None, timeout=5.0)
    except Exception:  # noqa: BLE001
        pass


def chat_sse(base_url: str, question: str, timeout: float) -> tuple[list[dict], int]:
    """调用 /api/chat，返回 (事件列表, 墙钟耗时毫秒)。"""
    body = json.dumps({"session_id": SESSION_ID, "question": question, "dataset": "shuyu"},
                          ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(
        f"{base_url}/api/chat",
        data=body,
        method="POST",
        headers={"Content-Type": "application/json", "Accept": "text/event-stream"},
    )
    events: list[dict] = []
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            for raw in resp:
                line = raw.decode("utf-8", "replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                payload = line[5:].strip()
                if not payload or payload == "[DONE]":
                    continue
                try:
                    ev = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                if isinstance(ev, dict):
                    events.append(ev)
                    if ev.get("type") == "done":
                        break
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")[:300]
        raise EvalError(f"HTTP {exc.code}: {detail}") from exc
    except urllib.error.URLError as exc:
        raise EvalError(f"连接失败: {exc.reason}") from exc
    except TimeoutError as exc:
        raise EvalError(f"请求超时（>{timeout:.0f}s）") from exc
    latency_ms = int((time.perf_counter() - t0) * 1000)
    return events, latency_ms


def extract_agent_payload(events: list[dict]) -> dict:
    """从 SSE 事件中提取 sql / result / error / attempts。"""
    out: dict[str, Any] = {
        "sql": "", "columns": None, "rows": None, "row_count": None,
        "errors": [], "attempts": None, "got_result": False,
    }
    for ev in events:
        etype = ev.get("type")
        if etype == "sql":
            if ev.get("sql"):
                out["sql"] = str(ev["sql"]).strip()
            if ev.get("attempts") is not None:
                out["attempts"] = ev.get("attempts")
        elif etype == "result":
            out["columns"] = ev.get("columns") or []
            out["rows"] = ev.get("rows") or []
            out["row_count"] = ev.get("row_count")
            out["got_result"] = True
        elif etype == "error":
            msg = str(ev.get("message") or "agent error")
            out["errors"].append(msg)
            if ev.get("sql") and not out["sql"]:
                out["sql"] = str(ev["sql"]).strip()
    return out


# --------------------------------------------------------------------------- #
# 结果归一化与执行结果比较
# --------------------------------------------------------------------------- #
def _norm_value(v: Any) -> Any:
    """与 app/db.py 的序列化口径保持一致，便于跨进程比较。"""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, dt.datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, (dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, Decimal):
        v = float(v)
    if isinstance(v, float):
        if math.isnan(v) or math.isinf(v):
            return None
        return round(v, 2)
    if isinstance(v, (bytes, bytearray)):
        return bytes(v).decode("utf-8", "ignore")
    return v


def _norm_row(row: Any) -> tuple:
    return tuple(_norm_value(v) for v in row)


def _multiset(rows: list[tuple]) -> Counter:
    return Counter(rows)


def _reorder_by_names(agent_cols: list[str], agent_rows: list[tuple], gold_cols: list[str]):
    """若列名集合一致，把智能体结果按 gold 的列顺序重排；否则返回 None。"""
    if len(agent_cols) != len(gold_cols):
        return None
    if len(set(agent_cols)) != len(agent_cols) or set(agent_cols) != set(gold_cols):
        return None
    idx = [agent_cols.index(c) for c in gold_cols]
    return [tuple(row[i] for i in idx) for row in agent_rows]


def compare_results(
    gold_cols: list[str], gold_rows: list[Any],
    agent_cols: list[str], agent_rows: list[Any],
) -> tuple[bool, bool, str]:
    """返回 (完全正确, 部分正确, 说明)。

    完全正确：列数、行数相同，且按行多重集比较一致（列顺序无关）；
    部分正确：列数相同、智能体行数更少，且其行多重集是 gold 的子集；
    列数不同时按列名集合尝试重排（再比一次）。
    """
    gc, ac = list(gold_cols or []), list(agent_cols or [])
    g_rows = [_norm_row(r) for r in (gold_rows or [])]
    a_rows = [_norm_row(r) for r in (agent_rows or [])]

    if len(gc) == len(ac) and len(g_rows) == len(a_rows):
        if _multiset(g_rows) == _multiset(a_rows):
            return True, False, "exact"
        reordered = _reorder_by_names(ac, a_rows, gc)
        if reordered is not None and _multiset(g_rows) == _multiset(reordered):
            return True, False, "exact_after_column_reorder"
    else:
        # 题目要求：列数不同也尝试按列名集合重排后再比一次
        _reorder_by_names(ac, a_rows, gc)

    if len(gc) == len(ac) and len(a_rows) < len(g_rows) and a_rows:
        if _multiset(a_rows) - _multiset(g_rows) == Counter():
            return False, True, "partial_subset"
        reordered = _reorder_by_names(ac, a_rows, gc)
        if reordered is not None and _multiset(reordered) - _multiset(g_rows) == Counter():
            return False, True, "partial_subset_after_column_reorder"

    reason = f"row_mismatch(gold={len(g_rows)},agent={len(a_rows)})" if len(gc) == len(ac) else \
        f"column_mismatch(gold={len(gc)},agent={len(ac)})"
    return False, False, reason


def execute_sql(con: duckdb.DuckDBPyConnection, sql: str) -> tuple[list[str], list[Any]]:
    cur = con.execute(sql)
    cols = [d[0] for d in (cur.description or [])]
    rows = cur.fetchall() if cols else []
    return cols, rows


# --------------------------------------------------------------------------- #
# 明细 CSV / 断点续跑
# --------------------------------------------------------------------------- #
def load_detail(path: Path) -> dict[int, dict]:
    if not path.exists():
        return {}
    rows: dict[int, dict] = {}
    try:
        with path.open(encoding="utf-8-sig", newline="") as f:
            for rec in csv.DictReader(f):
                if not rec.get("id"):
                    continue
                try:
                    rid = int(rec["id"])
                except (TypeError, ValueError):
                    continue
                rows[rid] = rec
    except Exception as exc:  # noqa: BLE001
        print(f"[warn] 读取已有结果失败，将重新开始：{exc}")
        return {}
    return rows


def atomic_write_text(path: Path, text: str, encoding: str = "utf-8") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding=encoding, newline="") as f:
            f.write(text)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def write_detail(path: Path, rows: dict[int, dict]) -> None:
    import io

    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_FIELDS, extrasaction="ignore")
    writer.writeheader()
    for rid in sorted(rows):
        rec = dict(rows[rid])
        writer.writerow({k: rec.get(k, "") for k in CSV_FIELDS})
    # utf-8-sig 方便 Excel/Numbers 直接打开中文
    atomic_write_text(path, buf.getvalue(), encoding="utf-8-sig")


# --------------------------------------------------------------------------- #
# 汇总
# --------------------------------------------------------------------------- #
def _as_bool(v: Any) -> bool:
    if isinstance(v, bool):
        return v
    return str(v).strip().lower() in {"1", "true", "yes"}


def _rate(num: int, den: int) -> float:
    return round(100.0 * num / den, 2) if den else 0.0


def p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    idx = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return round(float(ordered[idx]), 1)


def build_summary(
    bench: list[dict],
    detail: dict[int, dict],
    selected_ids: list[int],
    first_pass: dict[int, bool],
    base_url: str,
) -> dict:
    selected = [x for x in bench if x["id"] in set(selected_ids)]
    by_id = {x["id"]: x for x in selected}
    recs = [(by_id[rid], detail[rid]) for rid in selected_ids if rid in detail and rid in by_id]

    total = len(recs)
    correct = sum(1 for _, r in recs if _as_bool(r.get("correct")))
    partial = sum(1 for _, r in recs if _as_bool(r.get("partial")) and not _as_bool(r.get("correct")))
    errors = sum(1 for _, r in recs if str(r.get("error") or "").strip())
    latencies = [float(r.get("latency_ms") or 0) for _, r in recs]
    fp_vals = [first_pass[rid] for rid in selected_ids if rid in first_pass]

    def group_stats(key: str, order: list[str]) -> dict:
        out: dict[str, dict] = {}
        for name in order:
            sub = [(b, r) for b, r in recs if b.get(key) == name]
            if not sub:
                continue
            c = sum(1 for _, r in sub if _as_bool(r.get("correct")))
            p = sum(1 for _, r in sub if _as_bool(r.get("partial")) and not _as_bool(r.get("correct")))
            out[name] = {
                "total": len(sub),
                "correct": c,
                "partial": p,
                "wrong": len(sub) - c - p,
                "accuracy_pct": _rate(c, len(sub)),
            }
        return out

    return {
        "generated_at": dt.datetime.now().isoformat(timespec="seconds"),
        "base_url": base_url,
        "benchmark_total": len(bench),
        "evaluated": total,
        "correct": correct,
        "partial": partial,
        "wrong": total - correct - partial,
        "errors": errors,
        "accuracy": round(correct / total, 4) if total else 0.0,
        "accuracy_pct": _rate(correct, total),
        "partial_rate_pct": _rate(partial, total),
        "accuracy_with_partial_pct": _rate(correct + partial, total),
        "avg_latency_ms": round(statistics.fmean(latencies), 1) if latencies else None,
        "p95_latency_ms": p95(latencies),
        "sql_first_pass_rate_pct": _rate(sum(1 for v in fp_vals if v), len(fp_vals)),
        "sql_first_pass_basis": len(fp_vals),
        "by_type": group_stats("type", TYPE_ORDER),
        "by_difficulty": group_stats("difficulty", DIFF_ORDER),
    }


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def load_benchmark(path: Path) -> list[dict]:
    items: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise SystemExit(f"benchmark.jsonl 第 {lineno} 行不是合法 JSON：{exc}")
    return sorted(items, key=lambda x: int(x["id"]))


def check_health(base_url: str) -> dict | None:
    try:
        data = http_get_json(f"{base_url}/api/health", timeout=5.0)
        if not data.get("ok"):
            print(f"[FAIL] 服务健康检查未通过：{data}")
            return None
        return data
    except Exception as exc:  # noqa: BLE001
        print("=" * 74)
        print(f"[FAIL] 无法连接「数语」服务：{base_url}  ({exc})")
        print("请先在另一个终端启动服务：")
        print(f"  cd {ROOT}")
        print(f"  {sys.executable} -m uvicorn app.main:app --port 8848")
        print("启动后可用 curl 检查：")
        print(f"  curl -s {base_url}/api/health")
        print("=" * 74)
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="「数语」Execution Accuracy 评测")
    parser.add_argument("--limit", type=int, default=None, help="只跑前 N 条（按 id 升序）")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help=f"服务地址，默认 {DEFAULT_BASE_URL}")
    parser.add_argument("--force", action="store_true", help="忽略已有结果，强制重跑")
    parser.add_argument("--timeout", type=float, default=180.0, help="单条请求超时秒数，默认 180")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    bench = load_benchmark(BENCH_PATH)
    if not bench:
        print(f"[FAIL] 没有读到题目：{BENCH_PATH}")
        return 1
    if args.limit is not None:
        if args.limit <= 0:
            print("[FAIL] --limit 必须是正整数")
            return 1
        bench = bench[: args.limit]
    selected_ids = [int(x["id"]) for x in bench]

    health = check_health(base_url)
    if health is None:
        return 2
    print(f"[health] ok={health.get('ok')} model={health.get('model')} db={health.get('db')}")
    overview = health.get("overview") or {}
    if overview:
        print(f"[health] gmv={overview.get('gmv')} paid_orders={overview.get('paid_orders')} "
              f"date_range={overview.get('date_range')}")

    existing = {} if args.force else load_detail(DETAIL_PATH)
    detail = dict(existing)
    con = duckdb.connect(str(DB_PATH), read_only=True)

    print(f"[bench] 共 {len(bench)} 条待评测（--limit={args.limit}），已有结果 {len(existing)} 条")
    print("-" * 74)

    first_pass: dict[int, bool] = {}
    for i, item in enumerate(bench, 1):
        rid = int(item["id"])
        q = item["q"]
        gold_sql = item["sql"]
        tag = f"[{i}/{len(bench)}] id={rid} [{item['type']}/{item['difficulty']}]"

        old = existing.get(rid)
        if old is not None and str(old.get("q", "")) == q:
            print(f"{tag} skip（已有结果） {q[:38]}")
            continue

        print(f"{tag} {q}")
        agent_sql = ""
        error = ""
        latency_ms = 0
        correct = partial = False
        reason = ""

        try:
            reset_session(base_url)
            events, latency_ms = chat_sse(base_url, q, args.timeout)
            payload = extract_agent_payload(events)
            agent_sql = payload["sql"]
            if payload["errors"]:
                error = " | ".join(payload["errors"])[:500]
            if not payload["got_result"] and agent_sql:
                # SSE 中缺少 result 事件时，本地执行一次智能体 SQL 作为兜底
                try:
                    a_cols, a_rows = execute_sql(con, agent_sql)
                    payload["columns"], payload["rows"], payload["got_result"] = a_cols, a_rows, True
                except Exception as exc:  # noqa: BLE001
                    error = (error + f" | 本地执行 agent SQL 失败: {type(exc).__name__}: {exc}").strip(" |")
            if not agent_sql:
                error = error or "未返回 SQL"

            g_cols, g_rows = execute_sql(con, gold_sql)
            if payload["got_result"]:
                correct, partial, reason = compare_results(
                    g_cols, g_rows, payload["columns"] or [], payload["rows"] or []
                )
            else:
                reason = "no_agent_result"

            first_pass[rid] = payload["attempts"] == 0 and payload["got_result"] and not payload["errors"]
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"[:500]
            reason = "exception"
            first_pass[rid] = False

        detail[rid] = {
            "id": rid,
            "q": q,
            "correct": correct,
            "partial": partial,
            "agent_sql": agent_sql,
            "gold_sql": gold_sql,
            "error": error,
            "latency_ms": latency_ms,
        }
        write_detail(DETAIL_PATH, detail)

        mark = "✓ correct" if correct else ("◐ partial" if partial else "✗ wrong")
        print(f"         -> {mark}  ({reason}, {latency_ms} ms)")
        if error:
            print(f"         -> error: {error[:160]}")

    # 只按本次选中的题目汇总（断点续跑时包含已存在的记录）
    summary = build_summary(bench, detail, selected_ids, first_pass, base_url)
    atomic_write_text(SUMMARY_PATH, json.dumps(summary, ensure_ascii=False, indent=2) + "\n")

    print("-" * 74)
    print(f"[结果] {summary['correct']}/{summary['evaluated']} 完全正确，"
          f"{summary['partial']} 条部分正确，准确率 {summary['accuracy_pct']}%")
    print(f"[延迟] 平均 {summary['avg_latency_ms']} ms，P95 {summary['p95_latency_ms']} ms")
    print(f"[一次通过] {summary['sql_first_pass_rate_pct']}% "
          f"(n={summary['sql_first_pass_basis']})")
    for typ, st in summary["by_type"].items():
        print(f"  - {typ:<12} {st['correct']}/{st['total']} = {st['accuracy_pct']}%")
    print(f"[输出] {DETAIL_PATH.relative_to(ROOT)}")
    print(f"[输出] {SUMMARY_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
