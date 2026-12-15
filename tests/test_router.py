from unittest.mock import patch
import pytest
from free_llm_router import Router, AllProvidersFailedError, pack_data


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
        chaos_rates={"gemini": 1.0},  # 100% simulated 429 on Gemini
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
        sent_prompt = mock_groq.call_args[0][2]
        assert "[SCHEMA: err | count]" in sent_prompt


def test_all_providers_fail_with_chaos():
    llm = Router(
        providers=["gemini", "groq"],
        api_keys={"gemini": "fake-gem", "groq": "fake-groq"},
        chaos_rates={"gemini": 1.0, "groq": 1.0},
    )
    with pytest.raises(AllProvidersFailedError):
        llm.ask("Hello")