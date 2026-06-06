"""灵枢 - AI 对话服务（DeepSeek API 封装）"""
import json
import logging
from typing import Optional

import httpx

from ..config import DEEPSEEK_API_KEY, DEEPSEEK_BASE_URL, AI_MODEL

logger = logging.getLogger(__name__)

_client: Optional[httpx.AsyncClient] = None


def check_api_key() -> bool:
    key = DEEPSEEK_API_KEY
    return bool(key) and key.startswith("sk-")


async def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None or _client.is_closed:
        _client = httpx.AsyncClient(timeout=120)
    return _client


async def close_client():
    global _client
    if _client and not _client.is_closed:
        await _client.aclose()
        _client = None


def _parse_api_error(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        msg = body.get("error", {}).get("message") or body.get("message")
        if msg:
            return f"API 错误 ({resp.status_code}): {msg}"
    except (json.JSONDecodeError, AttributeError):
        pass
    text = resp.text[:200] if resp.text else ""
    return f"API 错误 ({resp.status_code}){': ' + text if text else ''}"


async def chat_complete(
    messages: list[dict],
    model: Optional[str] = None,
    temperature: float = 0.7,
    tools: Optional[list[dict]] = None,
) -> dict:
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model or AI_MODEL,
        "messages": messages,
        "temperature": temperature,
        "stream": False,
    }
    if tools:
        payload["tools"] = tools

    client = await get_client()
    resp = await client.post(
        f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
        headers=headers,
        json=payload,
    )
    if resp.status_code != 200:
        error = _parse_api_error(resp)
        logger.warning("DeepSeek API error: %s", error)
        return {"error": error}

    data = resp.json()
    msg = data["choices"][0]["message"]
    return {
        "role": "assistant",
        "content": msg.get("content", ""),
        "tool_calls": msg.get("tool_calls", []),
    }


async def chat_stream(
    messages: list[dict],
    model: Optional[str] = None,
    temperature: float = 0.7,
):
    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model or AI_MODEL,
        "messages": messages,
        "temperature": temperature,
        "stream": True,
    }

    client = await get_client()
    async with client.stream(
        "POST",
        f"{DEEPSEEK_BASE_URL}/v1/chat/completions",
        headers=headers,
        json=payload,
    ) as resp:
        if resp.status_code != 200:
            error = _parse_api_error(resp)
            logger.warning("DeepSeek stream error: %s", error)
            yield f"\n[{error}]"
            return

        async for line in resp.aiter_lines():
            if not line.startswith("data: "):
                continue
            data_str = line[6:].strip()
            if data_str == "[DONE]":
                break
            try:
                data = json.loads(data_str)
                delta = data.get("choices", [{}])[0].get("delta", {})
                if delta.get("content"):
                    yield delta["content"]
            except json.JSONDecodeError:
                continue


async def chat_sync(messages: list[dict], model: Optional[str] = None, temperature: float = 0.7) -> str:
    result = await chat_complete(messages, model, temperature)
    if "error" in result:
        return f"[API Error: {result['error']}]"
    return result.get("content", "")
