"""OpenAI API provider integration (server-side only)."""

from typing import Dict, List, Optional
import httpx
from app.config import get_settings


class ProviderError(Exception):
    def __init__(self, provider: str, message: str, status_code: int = 502):
        super().__init__(message)
        self.provider = provider
        self.message = message
        self.status_code = status_code


class OpenAIService:
    name = "openai"

    def __init__(self):
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return bool(self.settings.OPENAI_API_KEY.strip())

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
                "OpenAI API key is not configured on the server. Add OPENAI_API_KEY to .env or switch to Demo Mode.",
                status_code=400,
            )

        payload_messages = []
        if system_prompt:
            payload_messages.append({"role": "system", "content": system_prompt})
        payload_messages.extend(messages)

        headers = {
            "Authorization": f"Bearer {self.settings.OPENAI_API_KEY.strip()}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self.settings.OPENAI_MODEL,
            "messages": payload_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }

        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.post("https://api.openai.com/v1/chat/completions", headers=headers, json=body)
        except httpx.TimeoutException:
            raise ProviderError(self.name, "OpenAI request timed out. Please try again.", 504)
        except httpx.RequestError as exc:
            raise ProviderError(self.name, f"Network error reaching OpenAI: {exc.__class__.__name__}", 502)

        if resp.status_code == 401:
            raise ProviderError(self.name, "OpenAI rejected the API key (401 Unauthorized).", 401)
        if resp.status_code == 429:
            raise ProviderError(self.name, "OpenAI rate limit or quota exceeded (429). Wait and retry or switch providers.", 429)
        if resp.status_code >= 400:
            detail = ""
            try:
                detail = resp.json().get("error", {}).get("message", "")
            except Exception:
                detail = resp.text[:200]
            raise ProviderError(self.name, f"OpenAI API error ({resp.status_code}): {detail}", resp.status_code)

        data = resp.json()
        choice = data["choices"][0]["message"]["content"]
        tokens = data.get("usage", {}).get("total_tokens", 0)
        return {
            "content": choice,
            "provider": self.name,
            "model": self.settings.OPENAI_MODEL,
            "tokens_used": int(tokens),
            "is_demo": False,
        }

    def embed_texts(self, texts: List[str]) -> Optional[List[List[float]]]:
        if not self.is_configured() or not texts:
            return None
        headers = {
            "Authorization": f"Bearer {self.settings.OPENAI_API_KEY.strip()}",
            "Content-Type": "application/json",
        }
        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(
                    "https://api.openai.com/v1/embeddings",
                    headers=headers,
                    json={"model": self.settings.OPENAI_EMBEDDING_MODEL, "input": texts[:64]},
                )
            if resp.status_code == 200:
                items = sorted(resp.json().get("data", []), key=lambda x: x["index"])
                return [it["embedding"] for it in items]
        except Exception:
            return None
        return None
