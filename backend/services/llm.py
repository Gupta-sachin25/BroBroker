"""Configurable LLM wrapper. The app never needs an LLM to run: callers catch LLMUnavailable and fall back to data-only / template replies.

Backends (first configured wins):
  1. Emergent Universal Key through `emergentintegrations`: EMERGENT_LLM_KEY
  2. Free / direct HTTP APIs:
     - Google Gemini (free tier): LLM_PROVIDER=gemini + GEMINI_API_KEY
     - Groq (free tier):          LLM_PROVIDER=groq + GROQ_API_KEY
     - OpenRouter (:free models): LLM_PROVIDER=openrouter + OPENROUTER_API_KEY
     - OpenAI:                    LLM_PROVIDER=openai + OPENAI_API_KEY
If LLM_PROVIDER is unset, the first available key among GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, OPENAI_API_KEY is auto-selected.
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
HTTP_DEFAULT_MODEL = {
    "gemini": "gemini-3.8-flash",
    "groq": "llama-3.3-70b-versatile",
    "openrouter": "meta-llama/llama-3.3-70b-instruct:free",
    "openai": "gpt-4o-mini",
}
OPENAI_COMPAT_URLS = {
    "groq": ("https://api.groq.com/openai/v1/chat/completions", "GROQ_API_KEY"),
    "openrouter": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY"),
    "openai": ("https://api.openai.com/v1/chat/completions", "OPENAI_API_KEY"),
}


class LLMUnavailable(RuntimeError):
    pass


def _resolve_provider() -> str:
    explicit = os.environ.get("LLM_PROVIDER", "").strip().lower()
    if explicit:
        return explicit
    for env_key, prov in [("GEMINI_API_KEY", "gemini"), ("GROQ_API_KEY", "groq"),
                          ("OPENROUTER_API_KEY", "openrouter"), ("OPENAI_API_KEY", "openai")]:
        if os.environ.get(env_key):
            return prov
    return "gemini"


def provider_model() -> tuple[str, str]:
    if HAVE_EMERGENT and os.environ.get("EMERGENT_LLM_KEY"):
        prov = os.environ.get("LLM_PROVIDER", "openai").strip().lower()
        return prov, os.environ.get("LLM_MODEL") or "gpt-5.4"
    prov = _resolve_provider()
    return prov, os.environ.get("LLM_MODEL") or HTTP_DEFAULT_MODEL.get(prov, "")


def configured() -> bool:
    if HAVE_EMERGENT and os.environ.get("EMERGENT_LLM_KEY"):
        return True
    prov = _resolve_provider()
    if prov == "gemini":
        return bool(os.environ.get("GEMINI_API_KEY"))
    if prov in OPENAI_COMPAT_URLS:
        return bool(os.environ.get(OPENAI_COMPAT_URLS[prov][1]))
    return False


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
        if prov in OPENAI_COMPAT_URLS:
            url, env_key = OPENAI_COMPAT_URLS[prov]
            headers = {"Authorization": f"Bearer {os.environ[env_key]}"}
            if prov == "openrouter":
                headers["HTTP-Referer"] = os.environ.get("APP_URL", "http://localhost:3000")
                headers["X-Title"] = "BroBroker"
            r = await c.post(url, headers=headers,
                             json={"model": model, "messages": [{"role": "system", "content": system}, *history, {"role": "user", "content": user_text}]})
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()
        raise LLMUnavailable(f"unsupported provider: {prov}")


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
