import json
import re
from typing import Any


def extract_and_parse_json(raw_text: str) -> Any:
    """
    Extracts and repairs common LLM JSON formatting issues (markdown fences,
    leading/trailing prose, trailing commas) without external dependencies.
    """
    cleaned = raw_text.strip()

    # Strip markdown code fences if present
    fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    # Try direct parse first
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Extract outermost JSON object {...} or array [...]
    obj_start, obj_end = cleaned.find("{"), cleaned.rfind("}")
    arr_start, arr_end = cleaned.find("["), cleaned.rfind("]")

    candidates = []
    if obj_start != -1 and obj_end > obj_start:
        candidates.append((obj_start, cleaned[obj_start : obj_end + 1]))
    if arr_start != -1 and arr_end > arr_start:
        candidates.append((arr_start, cleaned[arr_start : arr_end + 1]))

    # Pick whichever structure appears earliest in the response
    candidates.sort(key=lambda item: item[0])

    for _, snippet in candidates:
        # Remove trailing commas before } or ]
        repaired = re.sub(r",\s*([}\]])", r"\1", snippet)
        try:
            return json.loads(repaired)
        except json.JSONDecodeError:
            continue

    raise ValueError(f"Could not parse valid JSON from LLM response: {raw_text[:120]}...")