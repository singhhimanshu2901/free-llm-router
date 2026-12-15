import os
import time
from typing import Any, Dict, List, Optional, Tuple
import requests

from .chaos import ChaosSimulator
from .compressor import build_compact_prompt


class AllProvidersFailedError(Exception):
    """Raised when every configured LLM provider fails."""
    pass


class Router:
    """
    Lightweight fallback router for free-tier LLM APIs
    (Google Gemini, Groq, and OpenRouter) with token compression
    and built-in chaos testing.
    """

    DEFAULT_MODELS = {
        "gemini": "gemini-2.5-flash",
        "groq": "llama-3.3-70b-versatile",
        "openrouter": "meta-llama/llama-3.3-70b-instruct:free",
    }

    def __init__(
        self,
        providers: Optional[List[str]] = None,
        api_keys: Optional[Dict[str, str]] = None,
        models: Optional[Dict[str, str]] = None,
        timeout: int = 20,
        cooldown_seconds: int = 60,
        chaos_rates: Optional[Dict[str, float]] = None,
        chaos_latency: Optional[Tuple[float, float]] = None,
    ):
        self.providers = [p.lower() for p in (providers or ["gemini", "groq", "openrouter"])]
        self.timeout = timeout
        self.cooldown_seconds = cooldown_seconds

        env_map = {
            "gemini": os.getenv("GEMINI_API_KEY", ""),
            "groq": os.getenv("GROQ_API_KEY", ""),
            "openrouter": os.getenv("OPENROUTER_API_KEY", ""),
        }
        self.api_keys = {**env_map, **(api_keys or {})}
        self.models = {**self.DEFAULT_MODELS, **(models or {})}
        self._rate_limited_until: Dict[str, float] = {}
        self.chaos = (
            ChaosSimulator(fail_rates=chaos_rates, latency_range=chaos_latency)
            if (chaos_rates or chaos_latency)
            else None
        )

    def _is_available(self, provider: str) -> bool:
        if not self.api_keys.get(provider):
            return False
        until = self._rate_limited_until.get(provider, 0)
        return time.time() >= until

    def _call_gemini(self, prompt: str, system: Optional[str]) -> str:
        model = self.models["gemini"]
        key = self.api_keys["gemini"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"

        payload: Dict = {
            "contents": [{"parts": [{"text": prompt}]}]
        }
        if system:
            payload["systemInstruction"] = {"parts": [{"text": system}]}

        resp = requests.post(url, json=payload, timeout=self.timeout)
        if resp.status_code == 429:
            raise RuntimeError("RATE_LIMIT")
        resp.raise_for_status()
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_openai_compatible(self, provider: str, url: str, prompt: str, system: Optional[str]) -> str:
        headers = {
            "Authorization": f"Bearer {self.api_keys[provider]}",
            "Content-Type": "application/json",
        }
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        payload = {
            "model": self.models[provider],
            "messages": messages,
        }
        resp = requests.post(url, headers=headers, json=payload, timeout=self.timeout)
        if resp.status_code == 429:
            raise RuntimeError("RATE_LIMIT")
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]

    def ask_with_meta(
        self,
        prompt: str,
        system: Optional[str] = None,
        context_data: Any = None,
    ) -> Tuple[str, str]:
        """Returns (response_text, provider_used)."""
        final_prompt = build_compact_prompt(prompt, context_data=context_data)
        errors: Dict[str, str] = {}

        for provider in self.providers:
            if not self._is_available(provider):
                errors[provider] = "Skipped (missing API key or in cooldown)"
                continue

            try:
                if self.chaos:
                    self.chaos.maybe_inject(provider)

                if provider == "gemini":
                    text = self._call_gemini(final_prompt, system)
                elif provider == "groq":
                    text = self._call_openai_compatible(
                        "groq",
                        "https://api.groq.com/openai/v1/chat/completions",
                        final_prompt,
                        system,
                    )
                elif provider == "openrouter":
                    text = self._call_openai_compatible(
                        "openrouter",
                        "https://openrouter.ai/api/v1/chat/completions",
                        final_prompt,
                        system,
                    )
                else:
                    errors[provider] = f"Unsupported provider: {provider}"
                    continue

                return text.strip(), provider

            except Exception as exc:
                if "RATE_LIMIT" in str(exc):
                    self._rate_limited_until[provider] = time.time() + self.cooldown_seconds
                errors[provider] = str(exc)

        raise AllProvidersFailedError(f"All providers failed: {errors}")

    def ask(
        self,
        prompt: str,
        system: Optional[str] = None,
        context_data: Any = None,
    ) -> str:
        """Returns response text from the first healthy provider."""
        text, _ = self.ask_with_meta(prompt, system=system, context_data=context_data)
        return text