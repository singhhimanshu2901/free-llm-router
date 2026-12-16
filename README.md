# free-llm-router

[![PyPI version](https://img.shields.io/pypi/v/free-llm-router.svg)](https://pypi.org/project/free-llm-router/)
[![DOI](https://zenodo.org/badge/github/1497343364.svg)](https://doi.org/10.5281/zenodo.25251641)
[![Python versions](https://img.shields.io/pypi/pyversions/free-llm-router.svg)](https://pypi.org/project/free-llm-router/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

**Zero-bloat, single-dependency LLM fallback router built for students, open-source builders, and hackathon teams running on free-tier APIs.**

Building AI agents, RAG pipelines, or hackathon prototypes on free-tier APIs (**Google Gemini**, **Groq**, **OpenRouter**) usually breaks the moment you hit a `429 Too Many Requests` rate limit, burn through context tokens, or get malformed JSON back from a fast open-source model. Heavy enterprise wrappers bring dozens of dependencies and configuration overhead—`free-llm-router` solves all of this with a single runtime dependency (`requests`).

---

## Why Use This for Hackathons & Open-Source Projects?

* **Zero Credit Card / Zero Bloat:** Built exclusively around free-tier cloud endpoints with only `requests` as a dependency—installs in seconds inside any Python script, FastAPI backend, or Docker container.
* **Survive Live Hackathon Demos (`429` Failover + Cooldowns):** When your primary free-tier API hits an RPM/TPM cap mid-demo, the router puts that key/provider into cooldown and switches to the next healthy provider without crashing your app.
* **Multi-Key Pool Rotation:** Combine multiple free-tier API keys per provider (`api_keys={"gemini": ["KEY_1", "KEY_2"]}`). If Key 1 gets rate-limited, it rotates to Key 2 before falling back to Groq or OpenRouter.
* **Stretch Free Token Quotas (`pack_data` & `cache_ttl`):** Compresses repetitive JSON/dictionary payloads into compact tabular schemas to reduce input tokens, and caches repeat queries in memory so you spend `0` tokens on duplicate prompts.
* **Broken LLM JSON Auto-Repair (`ask_json`):** Automatically strips markdown fences (` ```json `), extracts JSON objects/arrays from conversational replies, fixes trailing commas, and retries on a fallback provider if parsing still fails.
* **Built-in Chaos Testing (`chaos_rates`):** Simulate `429` rate limits and network latency locally before demo day without wasting real API quota.

---

## Installation

### Via PyPI (Recommended)
```bash
pip install free-llm-router
```

### Via Docker (GitHub Container Registry)
```bash
docker pull ghcr.io/singhhimanshu2901/free-llm-router:latest
```

---

## Quickstart

Set your free-tier API keys as environment variables (comma-separated keys are also supported for automatic multi-key rotation):

```bash
export GEMINI_API_KEY="your_gemini_key_1,your_gemini_key_2"
export GROQ_API_KEY="your_groq_key"
export OPENROUTER_API_KEY="your_openrouter_key"
```

### 1. Basic Routing with Automatic Failover & TTL Cache

```python
from free_llm_router import Router

llm = Router(
    providers=["gemini", "groq", "openrouter"],
    cache_ttl=300,  # Cache identical responses for 5 minutes (0 token cost)
)

# First call hits Gemini (or falls back to Groq/OpenRouter on 429)
reply, source = llm.ask_with_meta("Explain vector indexing in 2 crisp sentences.")
print(f"[{source}] {reply}")

# Second identical call within 5 minutes returns instantly from cache
reply_cached, source_cached = llm.ask_with_meta("Explain vector indexing in 2 crisp sentences.")
print(f"[{source_cached}] {reply_cached}")
```

### 2. Structured JSON Output with Auto-Repair (`ask_json`)

Ideal for AI agents, tool-calling workflows, and backend APIs where broken JSON breaks downstream code:

```python
from free_llm_router import Router

llm = Router()

data = llm.ask_json(
    prompt="Extract hackathon team details: Team MediTwin with 3 members building a preventive AI app.",
    system="Return keys: team_name, member_count, domain.",
)
print(data)
# {'team_name': 'MediTwin', 'member_count': 3, 'domain': 'preventive AI'}
```

### 3. Tabular Token Compression (`context_data`)

Sending large lists of logs, database rows, or RAG chunks as raw JSON wastes free-tier input tokens. Pass structured lists via `context_data` to automatically pack them into a compact schema:

```python
from free_llm_router import Router

llm = Router()

logs = [
    {"service": "auth", "status": 200, "latency_ms": 42},
    {"service": "billing", "status": 429, "latency_ms": 310},
    {"service": "search", "status": 503, "latency_ms": 890},
]

summary = llm.ask(
    prompt="Which service needs immediate attention and why?",
    context_data=logs,
)
print(summary)
```

### 4. Multi-Key Rotation & Chaos Testing Before Demo Day

Test how your application handles provider outages without burning real API requests:

```python
from free_llm_router import Router

llm = Router(
    providers=["gemini", "groq", "openrouter"],
    api_keys={
        "gemini": ["GEM_KEY_1", "GEM_KEY_2"],
        "groq": ["GROQ_KEY_1"],
        "openrouter": ["OR_KEY_1"],
    },
    chaos_rates={"gemini": 1.0},  # Simulate 429 failures on Gemini
    cooldown_seconds=60,
)

reply, used_provider = llm.ask_with_meta("Ping!")
print(f"Handled seamlessly by: {used_provider}")  # -> groq
```

---

## Default Free-Tier Models

| Provider | Default Model | Override Parameter |
| :--- | :--- | :--- |
| **Google Gemini** | `gemini-2.5-flash` | `models={"gemini": "..."}` |
| **Groq** | `llama-3.3-70b-versatile` | `models={"groq": "..."}` |
| **OpenRouter** | `meta-llama/llama-3.3-70b-instruct:free` | `models={"openrouter": "..."}` |

---

## Running Tests Locally

```bash
git clone https://github.com/singhhimanshu2901/free-llm-router.git
cd free-llm-router
pip install -e ".[dev]"
pytest -v
```

---

## Citation

If you use `free-llm-router` in academic projects, research papers, or open-source benchmarks, please cite it using its Zenodo DOI:

```bibtex
@software{singh_2026_free_llm_router,
  author       = {Himanshu Singh},
  title        = {free-llm-router: Zero-Bloat Fallback Router for Free-Tier LLM APIs},
  year         = 2026,
  publisher    = {Zenodo},
  doi          = {10.5281/zenodo.25251641},
  url          = {https://doi.org/10.5281/zenodo.25251641}
}
```

---

## Contributing & License

Contributions, bug reports, and new free-tier provider adapters are welcome! Open an issue or submit a Pull Request on [GitHub](https://github.com/singhhimanshu2901/free-llm-router).

Licensed under the [MIT License](LICENSE).
