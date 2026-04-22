"""
LLM client — abstraction over OpenAI-compatible APIs (OpenAI, Azure, Ollama, vLLM).
Handles prompt construction, streaming, retries, fallback chains.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, AsyncGenerator, Dict, List, Optional

import httpx
from loguru import logger

from api.core.config import get_settings
from api.core.exceptions import LLMException

settings = get_settings()


def _retry_delay_seconds(response: httpx.Response, attempt: int) -> float:
    retry_after = response.headers.get("retry-after")
    if retry_after:
        try:
            return min(max(float(retry_after), 0.5), 5.0)
        except ValueError:
            pass
    return min(2.0 * (attempt + 1), 8.0)


class LLMClient:
    """Async LLM client with retry and provider fallback."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
    ):
        self.base_url = (base_url or settings.LLM_BASE_URL).rstrip("/")
        self.api_key = api_key or settings.LLM_API_KEY
        self.model = model or settings.LLM_MODEL
        self._timeout = httpx.Timeout(120.0, connect=10.0)

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 2048,
        **kwargs: Any,
    ) -> str:
        """Non-streaming chat completion. Returns assistant message content."""
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            **kwargs,
        }

        last_exc: Optional[Exception] = None
        for attempt in range(settings.LLM_MAX_RETRIES):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        json=payload,
                        headers=self._headers(),
                    )
                    resp.raise_for_status()
                    data = resp.json()
                    return data["choices"][0]["message"]["content"]
            except httpx.HTTPStatusError as exc:
                last_exc = exc
                status_code = exc.response.status_code
                logger.warning(
                    f"LLM HTTP error (attempt {attempt + 1}): {status_code}",
                )
                if status_code == 429 and attempt < settings.LLM_MAX_RETRIES - 1:
                    await asyncio.sleep(_retry_delay_seconds(exc.response, attempt))
                    continue
                if status_code >= 500:
                    continue
                raise LLMException(f"LLM API error: {status_code}")
            except (httpx.ConnectError, httpx.ReadTimeout) as exc:
                last_exc = exc
                logger.warning(f"LLM connection error (attempt {attempt + 1}): {exc}")
                continue
            except Exception as exc:
                last_exc = exc
                logger.error(f"LLM unexpected error: {exc}")
                raise LLMException(str(exc))

        raise LLMException(f"LLM unavailable after {settings.LLM_MAX_RETRIES} retries: {last_exc}")

    async def generate_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.1,
        max_tokens: int = 2048,
    ) -> AsyncGenerator[str, None]:
        """Streaming chat completion. Yields content chunks."""
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    json=payload,
                    headers=self._headers(),
                ) as resp:
                    resp.raise_for_status()
                    async for line in resp.aiter_lines():
                        if not line.startswith("data: "):
                            continue
                        data_str = line[6:]
                        if data_str.strip() == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data_str)
                            delta = chunk["choices"][0].get("delta", {})
                            content = delta.get("content")
                            if content:
                                yield content
                        except (json.JSONDecodeError, KeyError, IndexError):
                            continue
        except Exception as exc:
            raise LLMException(f"LLM streaming error: {exc}")

    async def generate_json(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.0,
        max_tokens: int = 2048,
    ) -> Dict[str, Any]:
        """Generate and parse JSON response from LLM."""
        raw = await self.generate(messages, temperature=temperature, max_tokens=max_tokens)
        # Strip markdown code fences if present
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            lines = lines[1:]  # drop opening fence
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.error(f"Failed to parse LLM JSON: {exc}\nRaw: {raw[:500]}")
            raise LLMException(f"LLM returned invalid JSON: {exc}")


# Singleton
_llm_client: Optional[LLMClient] = None


def get_llm_client() -> LLMClient:
    global _llm_client
    if _llm_client is None:
        _llm_client = LLMClient()
    return _llm_client
