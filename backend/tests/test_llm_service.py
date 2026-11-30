from unittest.mock import patch

import pytest

try:
    from backend import llm_service
except ModuleNotFoundError:  # Running pytest from inside backend/
    import llm_service


def test_missing_api_key_fails_before_retrying_or_importing_sdk():
    with patch.object(llm_service.config, "GEMINI_API_KEY", ""):
        with pytest.raises(llm_service.LLMError, match="GEMINI_API_KEY is missing"):
            llm_service.call_gemini("test prompt")
