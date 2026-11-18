import os
import pytest


@pytest.mark.skipif(not os.getenv("GEMINI_API_KEY"), reason="GEMINI_API_KEY not configured")
def test_live_gemini_smoke():
    from services.llm import LLMService
    response = LLMService().generate_json(
        'Return JSON only: {"status":"ok","text":"smoke test"}'
    )
    assert response
