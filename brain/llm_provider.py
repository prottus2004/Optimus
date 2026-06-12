"""
brain/llm_provider.py
=====================
Pluggable LLM provider abstraction with a fallback chain:
    NIM (NVIDIA) -> Groq -> Gemini -> Ollama (local)

All providers expose a single interface:
    chat(messages: List[Dict], **kwargs) -> str

Environment variables (via .env / python-dotenv):
    NVIDIA_NIM_API_KEY  / NIM_API_KEY / NGC_API_KEY
    NIM_API_BASE_URL    (default: https://integrate.api.nvidia.com/v1)
    NIM_FAST_MODEL      (default: meta/llama-3.1-8b-instruct)
    GROQ_API_KEY
    GROQ_MODEL          (default: llama3-8b-8192)
    GEMINI_API_KEY
    GEMINI_MODEL        (default: gemini-1.5-flash)
    OLLAMA_BASE_URL     (default: http://localhost:11434)
    OLLAMA_MODEL        (default: llama3)
    LLM_PROVIDER_ORDER  (comma-separated, default: nim,groq,gemini,ollama)
    LLM_TIMEOUT         (seconds, default: 30)
"""

import json
import logging
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional, Type

import requests

# Load .env if python-dotenv is available (graceful fallback if not installed)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logger = logging.getLogger(__name__)

_TIMEOUT = int(os.getenv("LLM_TIMEOUT", "30"))


def _env(*keys: str, default: str = "") -> str:
    """Return the first non-empty env var from *keys*, or *default*."""
    for k in keys:
        v = os.getenv(k, "").strip()
        if v:
            return v
    return default


# ---------------------------------------------------------------------------
# Base class
# ---------------------------------------------------------------------------

class LLMProvider(ABC):
    """Abstract base for all LLM providers."""

    name: str = "base"

    @abstractmethod
    def chat(
        self,
        messages: List[Dict],
        temperature: float = 0.3,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> str:
        """Send *messages* and return the assistant reply as a plain string."""

    def is_available(self) -> bool:
        """Return True if the provider is configured and reachable."""
        return True


# ---------------------------------------------------------------------------
# NVIDIA NIM provider
# ---------------------------------------------------------------------------

class NIMProvider(LLMProvider):
    name = "nim"

    def __init__(self) -> None:
        self.api_key = _env("NVIDIA_NIM_API_KEY", "NIM_API_KEY", "NGC_API_KEY")
        self.base_url = _env(
            "NIM_API_BASE_URL",
            default="https://integrate.api.nvidia.com/v1",
        ).rstrip("/")
        self.model = _env("NIM_FAST_MODEL", default="meta/llama-3.1-8b-instruct")

    def is_available(self) -> bool:
        return bool(self.api_key)

    def chat(
        self,
        messages: List[Dict],
        temperature: float = 0.3,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> str:
        if not self.api_key:
            raise RuntimeError("NIM API key not configured.")

        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        resp = requests.post(url, json=payload, headers=headers, timeout=_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        choices = data.get("choices") or []
        if not choices:
            raise RuntimeError(f"Unexpected NIM response: {data}")
        content = choices[0].get("message", {}).get("content", "")
        if isinstance(content, list):
            content = "".join(
                p.get("text", "") if isinstance(p, dict) else str(p)
                for p in content
            )
        return str(content).strip()


# ---------------------------------------------------------------------------
# Groq provider
# ---------------------------------------------------------------------------

class GroqProvider(LLMProvider):
    name = "groq"

    def __init__(self) -> None:
        self.api_key = _env("GROQ_API_KEY")
        self.model = _env("GROQ_MODEL", default="llama3-8b-8192")

    def is_available(self) -> bool:
        return bool(self.api_key)

    def chat(
        self,
        messages: List[Dict],
        temperature: float = 0.3,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> str:
        try:
            from groq import Groq  # type: ignore
        except ImportError:
            raise RuntimeError("groq package not installed.")

        client = Groq(api_key=self.api_key)
        completion = client.chat.completions.create(
            model=kwargs.get("model", self.model),
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return completion.choices[0].message.content.strip()


# ---------------------------------------------------------------------------
# Google Gemini provider
# ---------------------------------------------------------------------------

class GeminiProvider(LLMProvider):
    name = "gemini"

    def __init__(self) -> None:
        self.api_key = _env("GEMINI_API_KEY", "GOOGLE_API_KEY")
        self.model = _env("GEMINI_MODEL", default="gemini-1.5-flash")

    def is_available(self) -> bool:
        return bool(self.api_key)

    def chat(
        self,
        messages: List[Dict],
        temperature: float = 0.3,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> str:
        try:
            import google.generativeai as genai  # type: ignore
        except ImportError:
            raise RuntimeError("google-generativeai package not installed.")

        genai.configure(api_key=self.api_key)
        model = genai.GenerativeModel(kwargs.get("model", self.model))

        # Convert OpenAI-style messages to Gemini format
        history: List[Dict] = []
        system_parts: List[str] = []
        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")
            if role == "system":
                system_parts.append(content)
            elif role == "user":
                history.append({"role": "user", "parts": [content]})
            elif role == "assistant":
                history.append({"role": "model", "parts": [content]})

        # Prepend system prompt to first user message if present
        if system_parts and history:
            first_user = history[0]["parts"][0]
            history[0]["parts"][0] = "\n".join(system_parts) + "\n\n" + first_user

        chat_session = model.start_chat(
            history=history[:-1] if len(history) > 1 else []
        )
        last_user_msg = history[-1]["parts"][0] if history else ""
        response = chat_session.send_message(
            last_user_msg,
            generation_config=genai.types.GenerationConfig(
                temperature=temperature,
                max_output_tokens=max_tokens,
            ),
        )
        return response.text.strip()


# ---------------------------------------------------------------------------
# Ollama (local) provider
# ---------------------------------------------------------------------------

class OllamaProvider(LLMProvider):
    name = "ollama"

    def __init__(self) -> None:
        self.base_url = _env(
            "OLLAMA_BASE_URL", default="http://localhost:11434"
        ).rstrip("/")
        self.model = _env("OLLAMA_MODEL", default="llama3")

    def is_available(self) -> bool:
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=2)
            return resp.status_code == 200
        except Exception:
            return False

    def chat(
        self,
        messages: List[Dict],
        temperature: float = 0.3,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> str:
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": kwargs.get("model", self.model),
            "messages": messages,
            "stream": False,
            "options": {"temperature": temperature, "num_predict": max_tokens},
        }
        resp = requests.post(url, json=payload, timeout=_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
        return data.get("message", {}).get("content", "").strip()


# ---------------------------------------------------------------------------
# Provider chain / router
# ---------------------------------------------------------------------------

_PROVIDER_REGISTRY: Dict[str, Type[LLMProvider]] = {
    "nim": NIMProvider,
    "groq": GroqProvider,
    "gemini": GeminiProvider,
    "ollama": OllamaProvider,
}


class LLMChain:
    """
    Tries providers in order until one succeeds.

    Order is controlled by the LLM_PROVIDER_ORDER env var
    (comma-separated, default: nim,groq,gemini,ollama).
    """

    def __init__(self) -> None:
        order_str = _env("LLM_PROVIDER_ORDER", default="nim,groq,gemini,ollama")
        order = [p.strip().lower() for p in order_str.split(",") if p.strip()]
        self._providers: List[LLMProvider] = []
        for name in order:
            cls = _PROVIDER_REGISTRY.get(name)
            if cls:
                self._providers.append(cls())
        if not self._providers:
            raise RuntimeError("No LLM providers configured.")

    def chat(
        self,
        messages: List[Dict],
        temperature: float = 0.3,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> str:
        """
        Try each provider in order. Return the first successful response.
        Raises RuntimeError if all providers fail.
        """
        last_error: Optional[Exception] = None
        for provider in self._providers:
            if not provider.is_available():
                logger.debug("Provider %s not available, skipping.", provider.name)
                continue
            try:
                logger.debug("Trying provider: %s", provider.name)
                result = provider.chat(
                    messages,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    **kwargs,
                )
                logger.debug("Provider %s succeeded.", provider.name)
                return result
            except Exception as exc:
                logger.warning("Provider %s failed: %s", provider.name, exc)
                last_error = exc

        raise RuntimeError(
            f"All LLM providers failed. Last error: {last_error}"
        )

    def chat_json(
        self,
        messages: List[Dict],
        temperature: float = 0.1,
        max_tokens: int = 1024,
        **kwargs: Any,
    ) -> Any:
        """
        Like chat(), but parses the response as JSON.
        Strips markdown code fences before parsing.
        """
        raw = self.chat(
            messages, temperature=temperature, max_tokens=max_tokens, **kwargs
        )
        # Strip ```json ... ``` fences
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            end = -1 if lines[-1].strip() == "```" else len(lines)
            cleaned = "\n".join(lines[1:end])
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            raise ValueError(
                f"LLM did not return valid JSON.\nRaw: {raw}\nError: {exc}"
            ) from exc

    @property
    def primary_provider(self) -> LLMProvider:
        """Return the first available provider (for direct use)."""
        for p in self._providers:
            if p.is_available():
                return p
        return self._providers[0]


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

_chain: Optional[LLMChain] = None


def get_llm_chain() -> LLMChain:
    """Return the module-level LLMChain singleton."""
    global _chain
    if _chain is None:
        _chain = LLMChain()
    return _chain


def llm_chat(
    messages: List[Dict],
    temperature: float = 0.3,
    max_tokens: int = 1024,
    **kwargs: Any,
) -> str:
    """Convenience wrapper around the global LLMChain."""
    return get_llm_chain().chat(
        messages, temperature=temperature, max_tokens=max_tokens, **kwargs
    )


def llm_chat_json(
    messages: List[Dict],
    temperature: float = 0.1,
    max_tokens: int = 1024,
    **kwargs: Any,
) -> Any:
    """Convenience wrapper — returns parsed JSON."""
    return get_llm_chain().chat_json(
        messages, temperature=temperature, max_tokens=max_tokens, **kwargs
    )
