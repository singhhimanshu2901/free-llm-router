# free-llm-router

[![PyPI version](https://img.shields.io/pypi/v/free-llm-router.svg)](https://pypi.org/project/free-llm-router/)
<!-- [![PyPI downloads](https://img.shields.io/pypi/dm/free-llm-router.svg)](https://pypi.org/project/free-llm-router/) -->
[![Python versions](https://img.shields.io/pypi/pyversions/free-llm-router.svg)](https://pypi.org/project/free-llm-router/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A lightweight, zero-bloat Python fallback router for free-tier LLM APIs (**Google Gemini**, **Groq**, and **OpenRouter**). Automatically detects `429` rate limits, timeouts, or server errors and seamlessly switches to the next healthy provider with built-in cooldown tracking.

---

## Features

- **Automatic Failover:** Switches to the next configured provider immediately on rate limits (`429`), timeouts, or `5xx` errors.
- **Smart Rate-Limit Cooldown:** Temporarily skips rate-limited providers for a configurable cooldown window instead of wasting latency on failing calls.
- **Zero Heavy SDK Bloat:** Built purely on `requests`—no massive vendor SDK dependencies required.
- **Provider Attribution:** Inspect exactly which provider served your response using `ask_with_meta()`.
- **Flexible Key & Model Overrides:** Load API keys automatically from environment variables or pass them explicitly per instance.

---

## Installation

```bash
pip install free-llm-router
```

---

## Quick Start

Set your free-tier API keys as environment variables and initialize `Router`:

```python
import os
from free_llm_router import Router

os.environ["GEMINI_API_KEY"] = "your-gemini-api-key"
os.environ["GROQ_API_KEY"] = "your-groq-api-key"
os.environ["OPENROUTER_API_KEY"] = "your-openrouter-api-key"

llm = Router(providers=["gemini", "groq", "openrouter"])

# Simple prompt
response = llm.ask("Explain HNSW vector indexing in 2 sentences.")
print(response)

# Track which provider answered
reply, used_provider = llm.ask_with_meta(
    prompt="Write a Python function for binary search.",
    system="You are a concise coding assistant."
)
print(f"[{used_provider}]\n{reply}")
```

---

## Default Models

| Provider | Environment Variable | Default Model |
| :--- | :--- | :--- |
| **Gemini** | `GEMINI_API_KEY` | `gemini-2.5-flash` |
| **Groq** | `GROQ_API_KEY` | `llama-3.3-70b-versatile` |
| **OpenRouter** | `OPENROUTER_API_KEY` | `meta-llama/llama-3.3-70b-instruct:free` |

---

## Custom Configuration & Error Handling

You can pass API keys directly, override default models, customize timeouts/cooldowns, and catch `AllProvidersFailedError` if every configured provider is unavailable:

```python
from free_llm_router import Router, AllProvidersFailedError

llm = Router(
    providers=["groq", "gemini", "openrouter"],
    api_keys={
        "groq": "gsk_...",
        "gemini": "AIza...",
    },
    models={
        "gemini": "gemini-2.5-flash",
        "groq": "llama-3.3-70b-versatile",
    },
    timeout=15,
    cooldown_seconds=60,
)

try:
    answer = llm.ask("Summarize this incident log.")
    print(answer)
except AllProvidersFailedError as err:
    print(f"Fallback exhausted: {err}")
```

---

## License

This project is licensed under the [MIT License](LICENSE).
