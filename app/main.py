#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""个人网站 + 「数语」智能体的服务入口：FastAPI + SSE 流式输出 + 数据集管理 + 博客。"""
from __future__ import annotations

import json
import time
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from .agent import DataAgent
from . import blog
from .config import ROOT, settings
from .datasets import get_datasets
from .db import get_db
from .llm import get_llm
from .semantic import get_semantic
from .usage_monitor import MONITOR

WEB_DIR = ROOT / "web"

SESSIONS: "OrderedDict[str, list]" = OrderedDict()
MAX_SESSIONS = 200
_AGENTS: dict[str, DataAgent] = {}


def agent_for(dataset_id: str | None = None) -> tuple[DataAgent, object]:
    """按数据集取（并缓存）智能体实例——每个数据集各自独立的知识与连接。"""
    ctx = get_datasets().get(dataset_id)
    if ctx.id not in _AGENTS:
        _AGENTS[ctx.id] = DataAgent(db=ctx.db, sem=ctx.sem)
    return _AGENTS[ctx.id], ctx


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_datasets()      # 预热：注册内置数据集
    agent_for(None)     # 预热：加载语义层与数据库连接
    yield


app = FastAPI(title="数语 ShuYu · 自然语言数据分析智能体", version="1.1.0",
              lifespan=lifespan)


@app.middleware("http")
async def no_cache_static(request, call_next):
    """静态资源一律不缓存：改了样式/脚本，刷新就能生效。"""
    resp = await call_next(request)
    p = request.url.path
    if p.startswith("/static/") or p in ("/", "/app", "/shuyu", "/blog", "/projects", "/about") or p.startswith("/blog/"):
        resp.headers["Cache-Control"] = "no-store, must-revalidate"
        resp.headers["Pragma"] = "no-cache"
    return resp
app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"],
)


@app.get("/api/health")
async def health() -> dict:
    llm = get_llm()
    _, ctx = agent_for(None)
    return {
        "ok": True,
        "llm_ready": llm.ready,
        "model": llm.model,
        "dataset": ctx.summary(),
        "overview": ctx.db.overview(),
    }


@app.get("/api/overview")
async def overview(dataset: str | None = None) -> dict:
    _, ctx = agent_for(dataset)
    db = ctx.db
    sem = ctx.sem
    base = {
        "dataset": ctx.summary(),
        "column_count": sum(len(v.get("columns", {})) for v in sem.tables.values()),
        "catalog": sem.catalog_text(),
        "tables": sem.table_stats(),
        "model": get_llm().model,
    }
    base["overview"] = db.overview()
    return base


SUGGESTIONS = {
    "shuyu": [
        "2024 年每个月的成交额趋势",
        "成交额最高的前五个品类",
        "618 和双 11 哪个卖得好",
        "不同会员等级的客单价对比",
        "各渠道的转化率谁最高",
        "退款率最高的品类是哪个",
        "新客和老客的客单价差多少",
        "一天中哪个小时下单最多",
    ],
}
GENERIC_SUGGESTIONS = [
    "这个数据集里有哪些字段",
    "总共有多少行数据",
    "按时间看整体的变化趋势",
    "数值最大的前十条记录",
]


@app.get("/api/suggestions")
async def suggestions(dataset: str | None = None) -> dict:
    _, ctx = agent_for(dataset)
    return {"items": SUGGESTIONS.get(ctx.id, GENERIC_SUGGESTIONS)}


@app.get("/api/models")
async def list_models() -> dict:
    return {"items": settings.model_list(), "default": settings.LLM_MODEL}


@app.get("/api/usage")
async def usage_snapshot() -> dict:
    """Token 用量监控：累计 / 今日 / 最近记录（进程内账本，重启清零）。"""
    snapshot = MONITOR.snapshot()
    # 公网访问者共享统计数据，不能返回其他访客的问题原文。
    snapshot["recent"] = [{k: v for k, v in row.items() if k != "question"}
                          for row in snapshot["recent"]]
    return snapshot


@app.get("/api/efforts")
async def list_efforts() -> dict:
    return {"items": settings.effort_list(), "default": settings.DEFAULT_EFFORT}


@app.get("/api/datasets")
async def list_datasets() -> dict:
    return {"items": get_datasets().list(), "active": get_datasets().active}


@app.post("/api/datasets/activate")
async def activate_dataset(request: Request) -> dict:
    body = await request.json()
    did = body.get("id")
    if not did:
        return JSONResponse({"error": "缺少数据集 id"}, status_code=400)
    try:
        info = get_datasets().activate(did)
    except KeyError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    return {"ok": True, "dataset": info}


@app.post("/api/datasets/upload")
async def upload_dataset(request: Request, filename: str, name: str | None = None) -> dict:
    raw = await request.body()
    if not raw:
        return JSONResponse({"error": "空文件"}, status_code=400)
    try:
        info = get_datasets().ingest(filename, raw, name)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)
    except Exception as exc:  # noqa: BLE001
        return JSONResponse({"error": f"导入失败：{exc}"}, status_code=500)
    return {"ok": True, "dataset": info}


@app.get("/api/datasets/{dataset_id}/schema")
async def dataset_schema(dataset_id: str) -> dict:
    try:
        ctx = get_datasets().get(dataset_id)
    except KeyError as exc:
        return JSONResponse({"error": str(exc)}, status_code=404)
    out = []
    for name, info in ctx.sem.tables.items():
        types: dict[str, str] = {}
        try:
            rows = ctx.db.con.execute(f'PRAGMA table_info("{name}")').fetchall()
            types = {r[1]: str(r[2]) for r in rows}
        except Exception:
            pass
        cols = [{"name": c, "type": types.get(c, ""), "desc": d}
                for c, d in info.get("columns", {}).items()]
        out.append({"table": name, "cn": info.get("cn", name),
                    "rows": info.get("rows"), "columns": cols})
    return {"dataset": ctx.summary(), "tables": out}


@app.get("/api/session/{sid}")
async def get_session(sid: str) -> dict:
    return {"turns": SESSIONS.get(sid, [])}


@app.post("/api/session/{sid}/reset")
async def reset_session(sid: str) -> dict:
    SESSIONS.pop(sid, None)
    return {"ok": True}


@app.post("/api/chat")
async def chat(request: Request) -> StreamingResponse:
    body = await request.json()
    question = (body.get("question") or "").strip()
    sid = body.get("session_id") or uuid.uuid4().hex[:12]
    dataset_id = body.get("dataset")
    model = body.get("model")
    effort = body.get("effort") or settings.DEFAULT_EFFORT
    if not question:
        return JSONResponse({"error": "问题不能为空"}, status_code=400)

    agent, ctx = agent_for(dataset_id)
    history = SESSIONS.get(sid, [])

    async def event_stream():
        turn = {"question": question, "time": int(time.time()), "sql": "",
                "title": "", "insight": "", "rewritten": ""}
        yield f"data: {json.dumps({'type': 'start', 'session_id': sid, 'dataset': ctx.id}, ensure_ascii=False)}\n\n"
        buf = ""
        last_flush = time.time()

        def delta_event():
            nonlocal buf
            ev = {"type": "insight_delta", "text": buf}
            buf = ""
            return f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"

        try:
            async for ev in agent.run(question, history, model=model, effort=effort):
                if ev["type"] == "insight_delta":
                    buf += ev["text"]
                    if len(buf) >= 24 or (time.time() - last_flush) > 0.06:
                        last_flush = time.time()
                        yield delta_event()
                    continue
                if buf:
                    last_flush = time.time()
                    yield delta_event()
                if ev["type"] == "sql":
                    turn["sql"] = ev["sql"]
                    turn["title"] = ev.get("title", "")
                elif ev["type"] == "rewrite":
                    turn["rewritten"] = ev["text"]
                elif ev["type"] == "insight_delta":
                    turn["insight"] += ev["text"]
                elif ev["type"] == "done":
                    if ev.get("usage"):
                        MONITOR.record(question, ev.get("usage"), ev.get("total_ms") or 0,
                                       model or settings.LLM_MODEL)
                    if turn["insight"]:
                        SESSIONS.setdefault(sid, []).append(turn)
                        if len(SESSIONS) > MAX_SESSIONS:
                            SESSIONS.popitem(last=False)
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
            if buf:
                yield delta_event()
        except Exception as exc:  # noqa: BLE001
            err = {"type": "error", "message": f"{type(exc).__name__}: {exc}"}
            yield f"data: {json.dumps(err, ensure_ascii=False)}\n\n"
            yield f"data: {json.dumps({'type': 'done', 'ok': False}, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_stream(), media_type="text/event-stream", headers={
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    })


# ---------------------------------------------------------------- 静态资源
app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


# ---------------------------------------------------------------- 个人网站（博客）
@app.get("/")
async def site_home() -> HTMLResponse:
    """个人网站首页：hero + 最新文章 + 项目速览。"""
    return HTMLResponse(blog.render_home())


@app.get("/blog")
async def site_blog() -> HTMLResponse:
    return HTMLResponse(blog.render_blog())


@app.get("/blog/{slug}")
async def site_post(slug: str):
    if blog.get_post(slug) is None:
        return HTMLResponse(blog.render_404(), status_code=404)
    html = blog.render_post(slug)
    return HTMLResponse(html)


@app.get("/projects")
async def site_projects() -> HTMLResponse:
    return HTMLResponse(blog.render_projects())


@app.get("/about")
async def site_about() -> HTMLResponse:
    return HTMLResponse(blog.render_about())


# ---------------------------------------------------------------- 「数语」智能体
@app.get("/shuyu")
async def shuyu_product() -> FileResponse:
    """数语产品页（Apple 风格滚动叙事），从这里进入 /app。"""
    return FileResponse(str(WEB_DIR / "shuyu.html"))


@app.get("/app")
async def agent_app() -> FileResponse:
    """数语智能体主界面（原首页，迁到 /app）。"""
    return FileResponse(str(WEB_DIR / "index.html"))


@app.get("/showcase")
async def showcase() -> FileResponse:
    return FileResponse(str(WEB_DIR / "showcase.html"))


@app.get("/usage")
async def usage_page() -> FileResponse:
    """Token 用量监控小页面（数据来自 /api/usage）。"""
    return FileResponse(str(WEB_DIR / "usage.html"))


@app.get("/favicon.ico")
async def favicon() -> JSONResponse:
    return JSONResponse({}, status_code=204)


def main() -> None:
    import uvicorn
    uvicorn.run("app.main:app", host=settings.HOST, port=settings.PORT, reload=False)


if __name__ == "__main__":
    main()
