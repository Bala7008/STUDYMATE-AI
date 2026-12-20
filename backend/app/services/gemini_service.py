"""Google Gemini API provider integration (server-side only)."""

from typing import Dict, List, Optional
import httpx
from app.config import get_settings
from app.services.openai_service import ProviderError


class GeminiService:
    name = "gemini"

    def __init__(self):
        self.settings = get_settings()

    def is_configured(self) -> bool:
        return bool(self.settings.GEMINI_API_KEY.strip())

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
                "Google Gemini API key is not configured on the server. Add GEMINI_API_KEY to .env or switch to Demo Mode.",
                status_code=400,
            )

        contents = []
        for m in messages:
            role = "model" if m.get("role") == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": m.get("content", "")}]})

        body: Dict = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }
        if system_prompt:
            body["systemInstruction"] = {"parts": [{"text": system_prompt}]}

        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.GEMINI_MODEL}:generateContent"
        )
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.settings.GEMINI_API_KEY.strip(),
        }

        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(url, headers=headers, json=body)
        except httpx.TimeoutException:
            raise ProviderError(self.name, "Google Gemini request timed out. Please try again.", 504)
        except httpx.RequestError as exc:
            raise ProviderError(self.name, f"Network error reaching Gemini: {exc.__class__.__name__}", 502)

        if resp.status_code in (401, 403):
            raise ProviderError(self.name, "Google Gemini rejected the API key or lacked permission.", resp.status_code)
        if resp.status_code == 429:
            raise ProviderError(self.name, "Google Gemini rate limit/quota exceeded (429). Wait and retry or switch providers.", 429)
        if resp.status_code >= 400:
            detail = ""
            try:
                detail = resp.json().get("error", {}).get("message", "")
            except Exception:
                detail = resp.text[:200]
            raise ProviderError(self.name, f"Gemini API error ({resp.status_code}): {detail}", resp.status_code)

        data = resp.json()
        candidates = data.get("candidates", [])
        if not candidates:
            raise ProviderError(self.name, "Gemini returned no response candidates.", 502)
        parts = candidates[0].get("content", {}).get("parts", [])
        text = "\n".join(p.get("text", "") for p in parts if "text" in p)
        usage = data.get("usageMetadata", {})
        tokens = int(usage.get("totalTokenCount", 0))
        return {
            "content": text,
            "provider": self.name,
            "model": self.settings.GEMINI_MODEL,
            "tokens_used": tokens,
            "is_demo": False,
        }

    def embed_texts(self, texts: List[str]) -> Optional[List[List[float]]]:
        if not self.is_configured() or not texts:
            return None
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.GEMINI_EMBEDDING_MODEL}:batchEmbedContents"
        )
        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self.settings.GEMINI_API_KEY.strip(),
        }
        requests_payload = [
            {
                "model": f"models/{self.settings.GEMINI_EMBEDDING_MODEL}",
                "content": {"parts": [{"text": t[:2000]}]},
            }
            for t in texts[:64]
        ]
        try:
            with httpx.Client(timeout=45.0) as client:
                resp = client.post(url, headers=headers, json={"requests": requests_payload})
            if resp.status_code == 200:
                return [e["values"] for e in resp.json().get("embeddings", [])]
        except Exception:
            return None
        return None
