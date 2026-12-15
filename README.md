# free-llm-router

A lightweight, zero-bloat Python fallback router for free-tier LLM APIs (**Google Gemini**, **Groq**, and **OpenRouter**). Automatically switches to the next healthy provider when a `429` rate limit or timeout occurs.

## Installation

```bash
pip install free-llm-router
```

## Quick Start

```python
import os
from free_llm_router import Router

os.environ["GEMINI_API_KEY"] = "your-gemini-key"
os.environ["GROQ_API_KEY"] = "your-groq-key"
os.environ["OPENROUTER_API_KEY"] = "your-openrouter-key"

llm = Router(providers=["gemini", "groq", "openrouter"])

# Simple response
print(llm.ask("Explain HNSW indexing in 2 lines."))

# Check which provider answered
reply, used_provider = llm.ask_with_meta("Write a Python binary search snippet.")
print(f"[{used_provider}] {reply}")
```