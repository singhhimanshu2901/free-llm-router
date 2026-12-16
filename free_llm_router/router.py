import os
import time
from typing import Any, Dict, List, Optional, Tuple, Union
import requests

from .cache import TTLCache
from .chaos import ChaosSimulator
from .compressor import build_compact_prompt
from .json_repair import extract_and_parse_json


class AllProvidersFailedError(Exception):
    """Raised when every configured LLM provider/key fails."""
    pass


class Router:
    """
    Lightweight fallback router for free-tier LLM APIs
    (Google Gemini, Groq, and OpenRouter) with multi-key rotation,
    TTL caching, JSON auto-repair, token compression, and chaos testing.
    """

    DEFAULT_MODELS = {
        "gemini": "gemini-2.5-flash",
        "groq": "llama-3.3-70b-versatile",
        "openrouter": "meta-llama/llama-3.3-70b-instruct:free",
    }

    def __init__(
        self,
        providers: Optional[List[str]] = None,
        api_keys: Optional[Dict[str, Union[str, List[str]]]] = None,
        models: Optional[Dict[str, str]] = None,
        timeout: int = 20,
        cooldown_seconds: int = 60,
        cache_ttl: Optional[int] = None,
        chaos_rates: Optional[Dict[str, float]] = None,
        chaos_latency: Optional[Tuple[float, float]] = None,
    ):
        self.providers = [p.lower() for p in (providers or ["gemini", "groq", "openrouter"])]
        self.timeout = timeout
        self.cooldown_seconds = cooldown_seconds

        env_map: Dict[str, Union[str, List[str]]] = {
            "gemini": os.getenv("GEMINI_API_KEY", ""),
            "groq": os.getenv("GROQ_API_KEY", ""),
            "openrouter": os.getenv("OPENROUTER_API_KEY", ""),
        }
        raw_keys = {**env_map, **(api_keys or {})}

        # Normalize single string or list of keys into a clean list per provider
        self.api_keys: Dict[str, List[str]] = {}
        for provider, val in raw_keys.items():
            p = provider.lower()
            if isinstance(val, list):
                self.api_keys[p] = [k.strip() for k in val if k and k.strip()]
            elif isinstance(val, str) and val.strip():
                # Also support comma-separated keys in env vars
                self.api_keys[p] = [k.strip() for k in val.split(",") if k.strip()]
            else:
                self.api_keys[p] = []

        self.models = {**self.DEFAULT_MODELS, **(models or {})}
        # Track cooldown per (provider, key_index)
        self._rate_limited_until: Dict[Tuple[str, int], float] = {}

        self.cache = TTLCache(ttl_seconds=cache_ttl) if cache_ttl and cache_ttl > 0 else None
        self.chaos = (
            ChaosSimulator(fail_rates=chaos_rates, latency_range=chaos_latency)
            if (chaos_rates or chaos_latency)
            else None
        )

    def _is_key_available(self, provider: str, key_idx: int) -> bool:
        until = self._rate_limited_until.get((provider, key_idx), 0)
        return time.time() >= until

    def _is_available(self, provider: str) -> bool:
        keys = self.api_keys.get(provider, [])
        return any(self._is_key_available(provider, idx) for idx in range(len(keys)))

    def _call_gemini(self, api_key: str, prompt: str, system: Optional[str]) -> str:
        model = self.models["gemini"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"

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

    def _call_openai_compatible(
        self, provider: str, api_key: str, url: str, prompt: str, system: Optional[str]
    ) -> str:
        headers = {
            "Authorization": f"Bearer {api_key}",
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

    def _invoke_provider(
        self, provider: str, api_key: str, prompt: str, system: Optional[str]
    ) -> str:
        if provider == "gemini":
            return self._call_gemini(api_key, prompt, system)
        if provider == "groq":
            return self._call_openai_compatible(
                "groq",
                api_key,
                "https://api.groq.com/openai/v1/chat/completions",
                prompt,
                system,
            )
        if provider == "openrouter":
            return self._call_openai_compatible(
                "openrouter",
                api_key,
                "https://openrouter.ai/api/v1/chat/completions",
                prompt,
                system,
            )
        raise ValueError(f"Unsupported provider: {provider}")

    def ask_with_meta(
        self,
        prompt: str,
        system: Optional[str] = None,
        context_data: Any = None,
        use_cache: bool = True,
    ) -> Tuple[str, str]:
        """Returns (response_text, provider_used)."""
        final_prompt = build_compact_prompt(prompt, context_data=context_data)
        cache_key = None

        if self.cache and use_cache:
            cache_key = self.cache.make_key(final_prompt, system, self.models)
            cached = self.cache.get(cache_key)
            if cached is not None:
                return cached, "cache"

        errors: Dict[str, str] = {}

        for provider in self.providers:
            keys = self.api_keys.get(provider, [])
            if not keys:
                errors[provider] = "Skipped (missing API key)"
                continue

            for idx, api_key in enumerate(keys):
                if not self._is_key_available(provider, idx):
                    errors[f"{provider}[{idx}]"] = "Skipped (key in cooldown)"
                    continue

                try:
                    if self.chaos:
                        self.chaos.maybe_inject(provider)

                    text = self._invoke_provider(provider, api_key, final_prompt, system).strip()
                    if self.cache and cache_key and use_cache:
                        self.cache.set(cache_key, text)
                    return text, provider

                except Exception as exc:
                    if "RATE_LIMIT" in str(exc):
                        self._rate_limited_until[(provider, idx)] = (
                            time.time() + self.cooldown_seconds
                        )
                    errors[f"{provider}[{idx}]"] = str(exc)

        raise AllProvidersFailedError(f"All providers failed: {errors}")

    def ask(
        self,
        prompt: str,
        system: Optional[str] = None,
        context_data: Any = None,
        use_cache: bool = True,
    ) -> str:
        """Returns response text from cache or the first healthy provider."""
        text, _ = self.ask_with_meta(
            prompt, system=system, context_data=context_data, use_cache=use_cache
        )
        return text

    def ask_json(
        self,
        prompt: str,
        system: Optional[str] = None,
        context_data: Any = None,
        use_cache: bool = True,
    ) -> Any:
        """
        Requests JSON output and automatically repairs markdown fences or trailing commas.
        Falls back to the next provider if a response cannot be parsed into valid JSON.
        """
        json_instruction = "Respond ONLY with valid JSON. Do not include explanations."
        merged_system = f"{system}\n{json_instruction}" if system else json_instruction
        final_prompt = build_compact_prompt(prompt, context_data=context_data)
        cache_key = None

        if self.cache and use_cache:
            cache_key = self.cache.make_key(final_prompt, merged_system, self.models)
            cached = self.cache.get(cache_key)
            if cached is not None:
                return extract_and_parse_json(cached)

        errors: Dict[str, str] = {}

        for provider in self.providers:
            keys = self.api_keys.get(provider, [])
            if not keys:
                errors[provider] = "Skipped (missing API key)"
                continue

            for idx, api_key in enumerate(keys):
                if not self._is_key_available(provider, idx):
                    errors[f"{provider}[{idx}]"] = "Skipped (key in cooldown)"
                    continue

                try:
                    if self.chaos:
                        self.chaos.maybe_inject(provider)

                    raw_text = self._invoke_provider(
                        provider, api_key, final_prompt, merged_system
                    ).strip()
                    parsed = extract_and_parse_json(raw_text)

                    if self.cache and cache_key and use_cache:
                        self.cache.set(cache_key, raw_text)
                    return parsed

                except Exception as exc:
                    if "RATE_LIMIT" in str(exc):
                        self._rate_limited_until[(provider, idx)] = (
                            time.time() + self.cooldown_seconds
                        )
                    errors[f"{provider}[{idx}]"] = str(exc)

        raise AllProvidersFailedError(f"All providers failed to return valid JSON: {errors}")