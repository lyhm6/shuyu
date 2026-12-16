#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据集管理器（Data Source Ingestion）
====================================
让「数语」不只能查内置的云途商城库，也能接任意 CSV / Excel：

    上传文件 → 解析（多 Sheet 支持）→ 类型推断与清洗 → 落库 DuckDB
             → 自动剖析（行数、空值、范围、枚举、示例）
             → 自动生成语义层（表描述 + 字段描述 + 通用规则）
             → 注册为可切换数据集

自动生成的语义层不会去「美化」字段含义——它只如实描述数据长什么样，
这已经足够让大模型写出正确的聚合、分组与时间序列查询。
"""
from __future__ import annotations

import io
import json
import re
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd

from .config import settings
from .db import Database
from .semantic import SemanticLayer

DATASETS_DIR = Path(settings.DATASETS_DIR)
BUILTIN_ID = "shuyu"


def _slug(text: str) -> str:
    base = re.sub(r"[^0-9a-zA-Z_]+", "_", text).strip("_").lower()
    if not base:
        base = "data"
    if base[0].isdigit():
        base = "t_" + base
    return base[:24]


def _quote(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def _read_any(filename: str, raw: bytes) -> dict[str, pd.DataFrame]:
    """返回 {表名: DataFrame}。CSV 一张表，Excel 每个 Sheet 一张表。"""
    lower = filename.lower()
    if lower.endswith((".xlsx", ".xls", ".xlsm")):
        sheets = pd.read_excel(io.BytesIO(raw), sheet_name=None, engine="openpyxl")
        out = {}
        for name, df in sheets.items():
            if df is None or df.empty:
                continue
            out[_slug(name)] = df
        return out
    # CSV：依次尝试常见编码
    last_err = None
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk", "latin-1"):
        try:
            df = pd.read_csv(io.BytesIO(raw), encoding=enc)
            return {_slug(Path(filename).stem): df}
        except UnicodeDecodeError as exc:  # 换下一个编码
            last_err = exc
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            break
    raise ValueError(f"无法解析文件：{last_err}")


def _clean_frame(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    # 列名清洗：去空白、去换行、重名加后缀
    cols, seen = [], {}
    for c in df.columns:
        name = str(c).strip().replace("\n", " ").replace("\r", " ")
        name = re.sub(r"\s+", " ", name)
        if not name:
            name = "col"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        else:
            seen[name] = 1
        cols.append(name)
    df.columns = cols
    # 去掉全空列、全空行
    df = df.dropna(axis=1, how="all").dropna(axis=0, how="all")
    # 类型推断：数值字符串 / 日期字符串
    for c in df.columns:
        s = df[c]
        if s.dtype == object:
            sample = s.dropna().astype(str).head(200)
            if len(sample) == 0:
                continue
            num = pd.to_numeric(sample.str.replace(",", "", regex=False), errors="coerce")
            if num.notna().mean() > 0.9 and sample.str.match(r"^-?[\d,\.]+$").mean() > 0.9:
                df[c] = pd.to_numeric(s.astype(str).str.replace(",", "", regex=False), errors="coerce")
                continue
            dt = pd.to_datetime(sample, errors="coerce", format="mixed")
            if dt.notna().mean() > 0.9 and sample.str.contains(r"[-/年月]").mean() > 0.6:
                df[c] = pd.to_datetime(s, errors="coerce", format="mixed")
    return df


def _profile(df: pd.DataFrame) -> dict:
    """逐列剖析，生成可直接喂给大模型的字段说明。"""
    cols = {}
    n = len(df)
    for c in df.columns:
        s = df[c]
        null_rate = float(s.isna().mean())
        nn = s.dropna()
        if pd.api.types.is_numeric_dtype(s):
            desc = f"数值型，范围 {nn.min():.4g} ~ {nn.max():.4g}，均值 {nn.mean():.4g}"
        elif pd.api.types.is_datetime64_any_dtype(s):
            desc = f"日期时间型，范围 {nn.min()} ~ {nn.max()}"
        else:
            uniq = nn.astype(str).nunique()
            if uniq <= 30:
                vals = "、".join(nn.astype(str).value_counts().index[:12])
                desc = f"分类字段，共 {uniq} 种取值：{vals}"
            else:
                vals = "、".join(nn.astype(str).head(3))
                desc = f"文本字段，约 {uniq} 种取值，示例：{vals}"
        if null_rate > 0:
            desc += f"；空值率 {null_rate * 100:.1f}%"
        cols[c] = desc
    return cols


def _build_semantic(dataset_name: str, tables: dict[str, pd.DataFrame],
                    profiles: dict[str, dict], source: str) -> dict:
    total_rows = sum(len(d) for d in tables.values())
    tmeta = {}
    for t, df in tables.items():
        tmeta[t] = {
            "cn": f"{dataset_name} · {t}",
            "desc": f"由 {source} 导入的数据表，共 {len(df):,} 行、{len(df.columns)} 列。",
            "rows": int(len(df)),
            "columns": profiles[t],
            "synonyms": [t, dataset_name],
        }
    numeric_cols = [c for t in profiles for c, d in profiles[t].items() if d.startswith("数值型")]
    date_cols = [c for t in profiles for c, d in profiles[t].items() if d.startswith("日期时间型")]
    metrics = {}
    if numeric_cols:
        for c in numeric_cols[:4]:
            metrics[f"{c} 的合计"] = f"SUM({c})，忽略空值。"
            metrics[f"{c} 的平均"] = f"AVG({c})，忽略空值。"
    return {
        "database": f"{dataset_name}（用户导入）",
        "summary": f"用户上传的数据集，共 {len(tables)} 张表、{total_rows:,} 行。",
        "tables": tmeta,
        "metrics": metrics,
        "rules": [
            "只允许生成一条 SELECT 查询，禁止任何写操作。",
            "只使用下面 Schema 中出现过的表名与字段名，禁止臆造。",
            "字段名包含空格或特殊字符时，用双引号包裹，例如 \"Order ID\"。",
            "金额、比率一律 ROUND(..., 2)；除法用 NULLIF 防止除零。",
            "问「趋势 / 逐月 / 逐年」时，按日期字段分组并 ORDER BY 时间，保证时间轴单调。",
            "问「排行 / 最高 / 最低」时返回前 10 名，并 ORDER BY 对应指标 DESC。",
            "占位值为空字符串或 NULL 的列，统计时按 NULL 处理。",
            "比较两个分组的指标时，如果两组行数差异很大，应同时输出平均值（AVG）或按天归一，"
            "不要只比合计，否则会把「样本少」误读成「效果差」。",
        ],
        "examples": [],
        "_meta": {
            "numeric_columns": numeric_cols,
            "date_columns": date_cols,
            "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        },
    }


@dataclass
class DatasetContext:
    id: str
    name: str
    db_path: str
    semantic_path: str
    meta: dict = field(default_factory=dict)
    _db: Database | None = None
    _sem: SemanticLayer | None = None

    @property
    def db(self) -> Database:
        if self._db is None:
            self._db = Database(self.db_path)
        return self._db

    @property
    def sem(self) -> SemanticLayer:
        if self._sem is None:
            self._sem = SemanticLayer(Path(self.semantic_path))
        return self._sem

    def summary(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "rows": self.meta.get("total_rows", 0),
            "tables": self.meta.get("tables", 0),
            "source": self.meta.get("source", ""),
        }


class DatasetManager:
    def __init__(self) -> None:
        DATASETS_DIR.mkdir(parents=True, exist_ok=True)
        self._cache: dict[str, DatasetContext] = {}
        self._active = BUILTIN_ID
        self._ensure_builtin()

    # ------------------------------------------------------------------
    def _ensure_builtin(self) -> None:
        # 每次启动都重写：把内置库的路径绑定到「当前机器上的项目根目录」，
        # 这样整个项目搬走或换一台电脑也依然可用。
        d = DATASETS_DIR / BUILTIN_ID
        d.mkdir(parents=True, exist_ok=True)
        info_path = d / "meta.json"
        if True:
            meta = {
                "id": BUILTIN_ID,
                "name": "云途商城 · 电商经营数据",
                "source": "内置数据集（2024 全年）",
                "db_path": settings.DB_PATH,
                "semantic_path": str(settings.SEMANTIC_PATH),
                "total_rows": 1600600,
                "tables": 6,
            }
            info_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    def _load_dir(self, d: Path) -> DatasetContext | None:
        info = d / "meta.json"
        if not info.exists():
            return None
        meta = json.loads(info.read_text(encoding="utf-8"))
        db_path = meta.get("db_path") or "data.duckdb"
        sem_path = meta.get("semantic_path") or "semantic.json"
        if not Path(db_path).is_absolute():
            db_path = str(d / db_path)
        if not Path(sem_path).is_absolute():
            sem_path = str(d / sem_path)
        if not Path(db_path).exists() or not Path(sem_path).exists():
            return None
        return DatasetContext(meta["id"], meta["name"], db_path, sem_path, meta)

    # ------------------------------------------------------------------
    def list(self) -> list[dict]:
        out = []
        for d in sorted(DATASETS_DIR.iterdir()):
            if not d.is_dir():
                continue
            ctx = self._cache.get(d.name) or self._load_dir(d)
            if ctx:
                self._cache[ctx.id] = ctx
                s = ctx.summary()
                s["active"] = ctx.id == self._active
                out.append(s)
        return out

    def get(self, dataset_id: str | None = None) -> DatasetContext:
        did = dataset_id or self._active
        if did in self._cache:
            return self._cache[did]
        d = DATASETS_DIR / did
        ctx = self._load_dir(d) if d.exists() else None
        if ctx is None:
            raise KeyError(f"数据集不存在：{did}")
        self._cache[did] = ctx
        return ctx

    def activate(self, dataset_id: str) -> dict:
        ctx = self.get(dataset_id)
        self._active = ctx.id
        return ctx.summary()

    @property
    def active(self) -> str:
        return self._active

    # ------------------------------------------------------------------
    def ingest(self, filename: str, raw: bytes, name: str | None = None) -> dict:
        if len(raw) > 120 * 1024 * 1024:
            raise ValueError("文件超过 120 MB 上限")
        frames = _read_any(filename, raw)
        if not frames:
            raise ValueError("文件里没有可用的数据表")

        ds_id = _slug(Path(filename).stem) + "_" + time.strftime("%H%M%S")
        root = DATASETS_DIR / ds_id
        root.mkdir(parents=True, exist_ok=True)
        db_path = root / "data.duckdb"

        cleaned, profiles, tables_meta = {}, {}, {}
        try:
            con = duckdb.connect(str(db_path))
            for tname, df in frames.items():
                if len(df) > 800_000:
                    df = df.head(800_000)
                df = _clean_frame(df)
                if df.empty:
                    continue
                tbl = _slug(tname)
                con.register("__df", df)
                con.execute(f"CREATE OR REPLACE TABLE {_quote(tbl)} AS SELECT * FROM __df")
                con.unregister("__df")
                cleaned[tbl] = df
                profiles[tbl] = _profile(df)
                tables_meta[tbl] = len(df)
            con.close()
        except Exception as exc:  # noqa: BLE001
            shutil.rmtree(root, ignore_errors=True)
            raise ValueError(f"导入失败：{exc}") from exc

        total_rows = int(sum(tables_meta.values()))
        display = name or Path(filename).stem
        semantic = _build_semantic(display, cleaned, profiles, filename)
        (root / "semantic.json").write_text(
            json.dumps(semantic, ensure_ascii=False, indent=2), encoding="utf-8")

        meta = {
            "id": ds_id,
            "name": display,
            "source": filename,
            "db_path": "data.duckdb",
            "semantic_path": "semantic.json",
            "total_rows": total_rows,
            "tables": len(tables_meta),
            "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "table_rows": tables_meta,
        }
        (root / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
        self._active = ds_id
        return self.get(ds_id).summary() | {"sample_columns": {
            t: list(profiles[t])[:8] for t in list(profiles)[:3]}}


_manager: DatasetManager | None = None


def get_datasets() -> DatasetManager:
    global _manager
    if _manager is None:
        _manager = DatasetManager()
    return _manager
