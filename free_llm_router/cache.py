import hashlib
import json
import time
from typing import Any, Dict, Optional, Tuple


class TTLCache:
    """Lightweight in-memory TTL cache to avoid duplicate free-tier LLM calls."""

    def __init__(self, ttl_seconds: int = 300, max_entries: int = 256):
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._store: Dict[str, Tuple[float, str]] = {}

    @staticmethod
    def make_key(prompt: str, system: Optional[str], models: Dict[str, str]) -> str:
        payload = json.dumps(
            {"prompt": prompt, "system": system or "", "models": models},
            sort_keys=True,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[str]:
        entry = self._store.get(key)
        if not entry:
            return None
        expires_at, value = entry
        if time.time() >= expires_at:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: str) -> None:
        if len(self._store) >= self.max_entries:
            oldest_key = next(iter(self._store))
            self._store.pop(oldest_key, None)
        self._store[key] = (time.time() + self.ttl_seconds, value)

    def clear(self) -> None:
        self._store.clear()