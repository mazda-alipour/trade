"""Pluggable LLM gateway. MVP default is manual (no external calls)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import httpx


class LLMProvider(Protocol):
    name: str

    def complete(self, prompt: str, system: str = "") -> str: ...


@dataclass
class ManualProvider:
    name: str = "manual"

    def complete(self, prompt: str, system: str = "") -> str:
        raise RuntimeError("manual mode: no LLM call; extract claims by hand")


@dataclass
class OpenAICompatibleProvider:
    name: str
    base_url: str
    api_key: str
    model: str
    timeout: float = 30.0

    def complete(self, prompt: str, system: str = "") -> str:
        if not self.base_url or not self.model:
            raise RuntimeError("LLM base_url/model not configured")
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        response = httpx.post(
            f"{self.base_url.rstrip('/')}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"} if self.api_key else {},
            json={"model": self.model, "messages": messages},
            timeout=self.timeout,
        )
        response.raise_for_status()
        return response.json()["choices"][0]["message"]["content"]


def build_provider(provider: str, base_url: str = "", api_key: str = "", model: str = "") -> LLMProvider:
    if provider in ("", "manual"):
        return ManualProvider()
    return OpenAICompatibleProvider(provider, base_url, api_key, model)
