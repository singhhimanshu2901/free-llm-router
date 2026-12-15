# free-llm-router

[![PyPI version](https://img.shields.io/pypi/v/free-llm-router.svg)](https://pypi.org/project/free-llm-router/)
[![DOI](https://zenodo.org/badge/github/1497343364.svg)](https://doi.org/10.5281/zenodo.25251641)
<!-- [![PyPI downloads](https://img.shields.io/pypi/dm/free-llm-router.svg)](https://pypi.org/project/free-llm-router/) -->
[![Python versions](https://img.shields.io/pypi/pyversions/free-llm-router.svg)](https://pypi.org/project/free-llm-router/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A lightweight, zero-bloat Python fallback router for free-tier LLM APIs (**Google Gemini**, **Groq**, and **OpenRouter**). Combines reactive `429` rate-limit failover with proactive **token compression** and built-in **chaos testing**.

---

## Features

- **Automatic Failover:** Switches to the next configured provider immediately on rate limits (`429`), timeouts, or `5xx` errors.
- **Smart Rate-Limit Cooldown:** Temporarily skips rate-limited providers for a configurable cooldown window instead of wasting latency on failing calls.
- **Proactive Token Compression (`context_data`):** Packs repetitive JSON/dict lists into compact tabular schemas to reduce free-tier token consumption without external dependencies.
- **Built-in Chaos Simulator (`chaos_rates`):** Inject simulated `429` failures and latency delays to verify fallback resilience without burning real API quota.
- **Zero Heavy SDK Bloat:** Built purely on `requests`.

---

## Installation

```bash
pip install free-llm-router
```

---

## Quick Start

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

## Token Compression & Chaos Testing (v0.2.0)

Pass structured lists via `context_data` to compress tokens automatically, and use `chaos_rates` to test failover behavior locally or in CI:

```python
from free_llm_router import Router, AllProvidersFailedError

logs = [
    {"timestamp": "10:01", "service": "auth", "status": 200},
    {"timestamp": "10:02", "service": "search", "status": 429},
]

llm = Router(
    providers=["gemini", "groq", "openrouter"],
    chaos_rates={"gemini": 0.5},       # Simulate 50% 429 rate-limit failures on Gemini
    chaos_latency=(0.1, 0.4),          # Simulate 100ms-400ms network jitter
    cooldown_seconds=60,
)

try:
    summary, provider = llm.ask_with_meta(
        prompt="Summarize anomalies in these service logs.",
        context_data=logs,
    )
    print(f"Answered by {provider}:\n{summary}")
except AllProvidersFailedError as err:
    print(f"Fallback exhausted: {err}")
```

---

## Default Models

| Provider | Environment Variable | Default Model |
| :--- | :--- | :--- |
| **Gemini** | `GEMINI_API_KEY` | `gemini-2.5-flash` |
| **Groq** | `GROQ_API_KEY` | `llama-3.3-70b-versatile` |
| **OpenRouter** | `OPENROUTER_API_KEY` | `meta-llama/llama-3.3-70b-instruct:free` |

---

## License

This project is licensed under the [MIT License](LICENSE).
