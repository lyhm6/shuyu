#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全局配置：所有可调参数集中在此，支持 .env 与环境变量覆盖。"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")


def _env(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


class Settings:
    # ---- 大模型（任意 OpenAI 兼容接口，默认 DeepSeek） ----
    LLM_BASE_URL: str = _env("SHUYU_LLM_BASE_URL", "https://api.deepseek.com/v1")
    LLM_API_KEY: str = _env("SHUYU_LLM_API_KEY", "") or _env("DEEPSEEK_API_KEY", "")
    LLM_MODEL: str = _env("SHUYU_LLM_MODEL", "deepseek-chat")
    LLM_TIMEOUT: float = float(_env("SHUYU_LLM_TIMEOUT", "120"))

    # 可切换的模型清单：id|显示名|一句话说明，多个用分号隔开
    MODELS_RAW: str = _env(
        "SHUYU_MODELS",
        "deepseek-chat|DeepSeek V3|通用对话与 SQL 生成，响应快;"
        "deepseek-reasoner|DeepSeek R1|深度推理，复杂问题更稳，速度略慢",
    )

    # 推理强度：影响模型、检索上下文规模、自愈轮数与自检
    EFFORTS: dict = {
        "fast": {"label": "快速", "desc": "响应最快，消耗最少", "model": None,
                 "repair": 0, "tables": 2, "fewshot": 1, "review": False},
        "standard": {"label": "标准", "desc": "平衡速度与精度", "model": None,
                     "repair": 2, "tables": 4, "fewshot": 3, "review": False},
        "deep": {"label": "深度", "desc": "自动切换 R1，多轮回检", "model": "deepseek-reasoner",
                 "repair": 3, "tables": 6, "fewshot": 5, "review": False},
        "max": {"label": "极致", "desc": "多轮自检，最慢最准", "model": "deepseek-reasoner",
                "repair": 4, "tables": 9, "fewshot": 8, "review": True},
    }
    DEFAULT_EFFORT: str = _env("SHUYU_EFFORT", "standard")

    @classmethod
    def effort_list(cls) -> list[dict]:
        return [{"id": k, **v} for k, v in cls.EFFORTS.items()]

    @staticmethod
    def model_list() -> list[dict]:
        out = []
        for item in Settings.MODELS_RAW.split(";"):
            parts = [p.strip() for p in item.split("|")]
            if not parts or not parts[0]:
                continue
            out.append({"id": parts[0],
                        "label": parts[1] if len(parts) > 1 else parts[0],
                        "desc": parts[2] if len(parts) > 2 else ""})
        return out
    TEMP_SQL: float = 0.0
    TEMP_TEXT: float = 0.4

    # ---- 数据库 ----
    DB_PATH: str = _env("SHUYU_DB_PATH", str(ROOT / "shuyu.duckdb"))
    SEMANTIC_PATH: str = _env("SHUYU_SEMANTIC_PATH", str(ROOT / "data" / "semantic.json"))
    DATASETS_DIR: str = _env("SHUYU_DATASETS_DIR", str(ROOT / "datasets"))
    MAX_ROWS: int = int(_env("SHUYU_MAX_ROWS", "2000"))      # 返回前端的行数上限
    QUERY_TIMEOUT: int = int(_env("SHUYU_QUERY_TIMEOUT", "20"))  # 单条 SQL 超时（秒）
    MAX_REPAIR: int = 2                                       # SQL 自动纠错轮数

    # ---- 智能体 ----
    MAX_HISTORY_TURNS: int = 6       # 多轮改写参考的最近轮数
    MAX_SCHEMA_TABLES: int = 4       # 单次注入的最大表数
    MAX_FEWSHOT: int = 3             # 少样本示例数

    # ---- 服务 ----
    HOST: str = _env("SHUYU_HOST", "127.0.0.1")
    PORT: int = int(_env("SHUYU_PORT", "8848"))


settings = Settings()
