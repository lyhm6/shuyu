#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大模型客户端：OpenAI 兼容协议，支持普通补全与流式补全，失败重试与用量统计。"""
from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from typing import AsyncIterator, Iterable

import httpx

from .config import settings


class LLMError(RuntimeError):
    pass


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cache_hit_tokens: int = 0
    cache_miss_tokens: int = 0
    calls: int = 0
    latency_ms: int = 0
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    def add(self, u: dict, ms: int) -> None:
        prompt = int(u.get("prompt_tokens") or 0)
        self.prompt_tokens += prompt
        self.completion_tokens += int(u.get("completion_tokens") or 0)
        # DeepSeek 返回 prompt_cache_hit_tokens / prompt_cache_miss_tokens；
        # 兼容 OpenAI 风格的 prompt_tokens_details.cached_tokens。
        hit = u.get("prompt_cache_hit_tokens")
        if hit is None:
            hit = (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0
        hit = int(hit or 0)
        miss = u.get("prompt_cache_miss_tokens")
        miss = int(miss) if miss is not None else max(prompt - hit, 0)
        self.cache_hit_tokens += hit
        self.cache_miss_tokens += miss
        self.calls += 1
        self.latency_ms += ms

    @property
    def total_tokens(self) -> int:
        return self.prompt_tokens + self.completion_tokens

    def as_dict(self) -> dict:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "cache_hit_tokens": self.cache_hit_tokens,
            "cache_miss_tokens": self.cache_miss_tokens,
            "total_tokens": self.total_tokens,
            "calls": self.calls,
            "llm_ms": self.latency_ms,
        }


class LLMClient:
    def __init__(self, base_url: str | None = None, api_key: str | None = None,
                 model: str | None = None):
        self.base_url = (base_url or settings.LLM_BASE_URL).rstrip("/")
        self.api_key = api_key or settings.LLM_API_KEY
        self.model = model or settings.LLM_MODEL
        self._client: httpx.AsyncClient | None = None

    @property
    def ready(self) -> bool:
        return bool(self.api_key)

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(settings.LLM_TIMEOUT, connect=15.0),
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    # ------------------------------------------------------------------
    async def chat(self, messages: Iterable[dict], *, temperature: float = 0.0,
                   json_mode: bool = False, max_tokens: int = 2000,
                   usage: Usage | None = None, model: str | None = None) -> str:
        if not self.api_key:
            raise LLMError("未配置 API Key：请在 .env 中设置 SHUYU_LLM_API_KEY")
        payload = {
            "model": model or self.model,
            "messages": list(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        if json_mode:
            payload["response_format"] = {"type": "json_object"}

        last_err = None
        for attempt in range(3):
            t0 = time.time()
            try:
                client = await self._get_client()
                resp = await client.post(f"{self.base_url}/chat/completions", json=payload)
                if resp.status_code >= 400:
                    raise LLMError(f"LLM HTTP {resp.status_code}: {resp.text[:300]}")
                data = resp.json()
                msg = data["choices"][0]["message"]["content"] or ""
                if usage is not None:
                    usage.add(data.get("usage") or {}, int((time.time() - t0) * 1000))
                return msg
            except (httpx.HTTPError, LLMError, KeyError, ValueError) as exc:
                last_err = exc
                if attempt < 2:
                    await asyncio.sleep(1.2 * (attempt + 1))
        raise LLMError(f"大模型调用失败：{last_err}")

    # ------------------------------------------------------------------
    async def chat_stream(self, messages: Iterable[dict], *, temperature: float = 0.4,
                          max_tokens: int = 1200, usage: Usage | None = None,
                          model: str | None = None) -> AsyncIterator[str]:
        if not self.api_key:
            raise LLMError("未配置 API Key：请在 .env 中设置 SHUYU_LLM_API_KEY")
        payload = {
            "model": model or self.model,
            "messages": list(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        t0 = time.time()
        client = await self._get_client()
        async with client.stream("POST", f"{self.base_url}/chat/completions", json=payload) as resp:
            if resp.status_code >= 400:
                body = await resp.aread()
                raise LLMError(f"LLM HTTP {resp.status_code}: {body[:300]!r}")
            async for line in resp.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                chunk = line[5:].strip()
                if chunk == "[DONE]":
                    break
                try:
                    obj = json.loads(chunk)
                except json.JSONDecodeError:
                    continue
                if usage is not None and obj.get("usage"):
                    usage.add(obj["usage"], 0)
                for ch in obj.get("choices") or []:
                    delta = ch.get("delta") or {}
                    text = delta.get("content")
                    if text:
                        yield text
        if usage is not None:
            usage.latency_ms += int((time.time() - t0) * 1000)


_shared: LLMClient | None = None


def get_llm() -> LLMClient:
    global _shared
    if _shared is None:
        _shared = LLMClient()
    return _shared
