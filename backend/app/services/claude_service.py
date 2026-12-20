"""Anthropic Claude API provider integration (server-side only)."""

from typing import Dict, List
import httpx
from app.config import get_settings
from app.services.openai_service import ProviderError


class ClaudeService:
    name = "claude"

    def __init__(self):
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return bool(self.settings.ANTHROPIC_API_KEY.strip())

    def chat(
        self,
        messages: List[Dict[str, str]],
        system_prompt: str = "",
        temperature: float = 0.4,
        max_tokens: int = 1200,
    ) -> Dict:
        if not self.is_configured():
            raise ProviderError(
                self.name,
                "Anthropic Claude API key is not configured on the server. Add ANTHROPIC_API_KEY to .env or switch to Demo Mode.",
                status_code=400,
            )

        clean_msgs = [
            {"role": m["role"] if m["role"] in ("user", "assistant") else "user", "content": m["content"]}
            for m in messages
        ]

        headers = {
            "x-api-key": self.settings.ANTHROPIC_API_KEY.strip(),
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        body: Dict = {
            "model": self.settings.ANTHROPIC_MODEL,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": clean_msgs,
        }
        if system_prompt:
            body["system"] = system_prompt

        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.post("https://api.anthropic.com/v1/messages", headers=headers, json=body)
        except httpx.TimeoutException:
            raise ProviderError(self.name, "Anthropic Claude request timed out. Please try again.", 504)
        except httpx.RequestError as exc:
            raise ProviderError(self.name, f"Network error reaching Anthropic: {exc.__class__.__name__}", 502)

        if resp.status_code == 401:
            raise ProviderError(self.name, "Anthropic rejected the API key (401 Unauthorized).", 401)
        if resp.status_code == 429:
            raise ProviderError(self.name, "Anthropic Claude rate limit exceeded (429). Wait and retry or switch providers.", 429)
        if resp.status_code >= 400:
            detail = ""
            try:
                detail = resp.json().get("error", {}).get("message", "")
            except Exception:
                detail = resp.text[:200]
            raise ProviderError(self.name, f"Claude API error ({resp.status_code}): {detail}", resp.status_code)

        data = resp.json()
        blocks = data.get("content", [])
        text = "\n".join(b.get("text", "") for b in blocks if b.get("type") == "text")
        usage = data.get("usage", {})
        tokens = int(usage.get("input_tokens", 0)) + int(usage.get("output_tokens", 0))
        return {
            "content": text,
            "provider": self.name,
            "model": self.settings.ANTHROPIC_MODEL,
            "tokens_used": tokens,
            "is_demo": False,
        }
