"""Configurable LLM wrapper. The app never needs an LLM to run: callers catch LLMUnavailable and fall back to data-only / template replies.

Backends (first that is configured wins):
  1. Emergent Universal Key through `emergentintegrations` (only installable on Emergent): EMERGENT_LLM_KEY
  2. Direct HTTP: LLM_PROVIDER=gemini + GEMINI_API_KEY, or LLM_PROVIDER=openai + OPENAI_API_KEY
Environment: LLM_PROVIDER (openai | gemini | anthropic[Emergent key only]), LLM_MODEL (optional; sensible default per provider).
Keys are read from the environment and never logged.
"""
from __future__ import annotations

import logging
import os
import uuid
from typing import AsyncIterator

import httpx

try:  # optional: only available on Emergent
    from emergentintegrations.llm.chat import LlmChat, StreamDone, TextDelta, UserMessage
    HAVE_EMERGENT = True
except Exception:  # pragma: no cover
    HAVE_EMERGENT = False

log = logging.getLogger("services.llm")
HTTP_DEFAULT_MODEL = {"openai": "gpt-4o-mini", "gemini": "gemini-2.0-flash"}


class LLMUnavailable(RuntimeError):
    pass


def provider_model() -> tuple[str, str]:
    prov = os.environ.get("LLM_PROVIDER", "openai")
    return prov, os.environ.get("LLM_MODEL") or ("gpt-5.4" if HAVE_EMERGENT and os.environ.get("EMERGENT_LLM_KEY") else HTTP_DEFAULT_MODEL.get(prov, ""))


def configured() -> bool:
    prov = os.environ.get("LLM_PROVIDER", "openai")
    return bool((HAVE_EMERGENT and os.environ.get("EMERGENT_LLM_KEY")) or (prov == "gemini" and os.environ.get("GEMINI_API_KEY"))
                or (prov == "openai" and os.environ.get("OPENAI_API_KEY")))


def _emergent_chat(system: str, history: list[dict], session_id: str | None):
    prov, model = provider_model()
    msgs = [{"role": "system", "content": system}, *history]
    return LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=session_id or str(uuid.uuid4()), system_message=system,
                   initial_messages=msgs).with_model(prov, model)


async def _http_complete(system: str, history: list[dict], user_text: str) -> str:
    prov, model = provider_model()
    async with httpx.AsyncClient(timeout=40.0) as c:
        if prov == "gemini":
            contents = [{"role": "model" if m["role"] == "assistant" else "user", "parts": [{"text": m["content"]}]} for m in history]
            contents.append({"role": "user", "parts": [{"text": user_text}]})
            r = await c.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                             headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                             json={"systemInstruction": {"parts": [{"text": system}]}, "contents": contents})
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()
        r = await c.post("https://api.openai.com/v1/chat/completions", headers={"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                         json={"model": model, "messages": [{"role": "system", "content": system}, *history, {"role": "user", "content": user_text}]})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"].strip()


async def complete(system: str, history: list[dict], user_text: str, session_id: str | None = None) -> str:
    if not configured():
        raise LLMUnavailable("no LLM key configured")
    try:
        if HAVE_EMERGENT and os.environ.get("EMERGENT_LLM_KEY"):
            return (await _emergent_chat(system, history, session_id).send_message(UserMessage(text=user_text))).strip()
        return await _http_complete(system, history, user_text)
    except Exception as exc:  # network / budget / provider errors
        log.warning("LLM call failed: %s", type(exc).__name__)
        raise LLMUnavailable(str(exc)[:200]) from exc


async def stream(system: str, history: list[dict], user_text: str, session_id: str | None = None) -> AsyncIterator[str]:
    if not configured():
        raise LLMUnavailable("no LLM key configured")
    try:
        if HAVE_EMERGENT and os.environ.get("EMERGENT_LLM_KEY"):
            async for ev in _emergent_chat(system, history, session_id).stream_message(UserMessage(text=user_text)):
                if isinstance(ev, TextDelta):
                    yield ev.content
                elif isinstance(ev, StreamDone):
                    break
        else:  # direct HTTP providers: one chunk
            yield await _http_complete(system, history, user_text)
    except Exception as exc:
        log.warning("LLM stream failed: %s", type(exc).__name__)
        raise LLMUnavailable(str(exc)[:200]) from exc
