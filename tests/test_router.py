from unittest.mock import patch
import pytest
from free_llm_router import (
    Router,
    AllProvidersFailedError,
    pack_data,
    extract_and_parse_json,
)


def test_pack_data_tabular_compression():
    records = [
        {"id": 1, "service": "auth", "status": "ok"},
        {"id": 2, "service": "billing", "status": "429"},
    ]
    packed = pack_data(records)
    assert "[SCHEMA: id | service | status]" in packed
    assert "1 | auth | ok" in packed
    assert "2 | billing | 429" in packed


def test_chaos_triggers_fallback_and_cooldown():
    llm = Router(
        providers=["gemini", "groq"],
        api_keys={"gemini": "fake-gem", "groq": "fake-groq"},
        chaos_rates={"gemini": 1.0},
        cooldown_seconds=30,
    )

    with patch.object(llm, "_call_openai_compatible", return_value="Fallback OK") as mock_groq:
        reply, used = llm.ask_with_meta(
            "Analyze logs",
            context_data=[{"err": 429, "count": 5}],
        )
        assert reply == "Fallback OK"
        assert used == "groq"
        assert not llm._is_available("gemini")
        sent_prompt = mock_groq.call_args[0][3]
        assert "[SCHEMA: err | count]" in sent_prompt


def test_multi_key_rotation_within_same_provider():
    llm = Router(
        providers=["gemini", "groq"],
        api_keys={"gemini": ["gem-key-1", "gem-key-2"], "groq": "groq-key-1"},
        cooldown_seconds=60,
    )

    def side_effect(api_key, prompt, system):
        if api_key == "gem-key-1":
            raise RuntimeError("RATE_LIMIT")
        return "Answered by second Gemini key"

    with patch.object(llm, "_call_gemini", side_effect=side_effect):
        reply, used = llm.ask_with_meta("Hello")
        assert reply == "Answered by second Gemini key"
        assert used == "gemini"
        assert not llm._is_key_available("gemini", 0)
        assert llm._is_key_available("gemini", 1)


def test_ttl_cache_avoids_duplicate_api_calls():
    llm = Router(
        providers=["gemini"],
        api_keys={"gemini": "fake-gem"},
        cache_ttl=120,
    )

    with patch.object(llm, "_call_gemini", return_value="Cached Result") as mock_gem:
        r1, p1 = llm.ask_with_meta("What is HNSW?")
        r2, p2 = llm.ask_with_meta("What is HNSW?")
        assert r1 == "Cached Result" and p1 == "gemini"
        assert r2 == "Cached Result" and p2 == "cache"
        assert mock_gem.call_count == 1


def test_ask_json_repairs_markdown_and_trailing_commas():
    broken_output = """Here is the data:
    ```json
    {
      "status": "ok",
      "items": [1, 2, 3,],
    }
    ```
    """
    parsed = extract_and_parse_json(broken_output)
    assert parsed == {"status": "ok", "items": [1, 2, 3]}

    llm = Router(providers=["gemini"], api_keys={"gemini": "fake-gem"})
    with patch.object(llm, "_call_gemini", return_value=broken_output):
        result = llm.ask_json("Return status")
        assert result["status"] == "ok"


def test_all_providers_fail_with_chaos():
    llm = Router(
        providers=["gemini", "groq"],
        api_keys={"gemini": "fake-gem", "groq": "fake-groq"},
        chaos_rates={"gemini": 1.0, "groq": 1.0},
    )
    with pytest.raises(AllProvidersFailedError):
        llm.ask("Hello")