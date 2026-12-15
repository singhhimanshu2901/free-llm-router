FROM python:3.11-slim

LABEL org.opencontainers.image.source="https://github.com/singhhimanshu2901/free-llm-router"
LABEL org.opencontainers.image.description="Zero-bloat fallback router container for free-tier LLM APIs (Gemini, Groq, OpenRouter)"
LABEL org.opencontainers.image.licenses="MIT"

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY free_llm_router ./free_llm_router

RUN pip install --no-cache-dir .

ENTRYPOINT ["python", "-c", "import sys; from free_llm_router import Router; prompt = ' '.join(sys.argv[1:]) or 'Say hello in one line.'; print(Router().ask(prompt))"]