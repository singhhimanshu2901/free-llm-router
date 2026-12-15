from typing import Any


def pack_data(data: Any) -> str:
    """
    Compresses repetitive dicts/lists into a compact tabular schema format
    to reduce free-tier LLM input tokens without external dependencies.
    """
    if isinstance(data, list) and data and all(isinstance(item, dict) for item in data):
        keys = list(data[0].keys())
        if all(list(item.keys()) == keys for item in data):
            header = " | ".join(str(k) for k in keys)
            rows = [
                " | ".join(str(item.get(k, "")).replace("\n", " ") for k in keys)
                for item in data
            ]
            return f"[SCHEMA: {header}]\n" + "\n".join(rows)

    if isinstance(data, dict):
        return "\n".join(f"{k}: {pack_data(v)}" for k, v in data.items())

    if isinstance(data, list):
        return ", ".join(pack_data(v) for v in data)

    return str(data)


def build_compact_prompt(prompt: str, context_data: Any = None) -> str:
    """Appends token-compressed context data to a user prompt if provided."""
    if context_data is None:
        return prompt
    packed = pack_data(context_data)
    return f"{prompt}\n\nContext Data:\n{packed}"