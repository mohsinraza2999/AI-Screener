import pytest

import langchain_openai
from app.model.schemas import LLMModel
from app.services.llm.errors import LLMServiceError
from app.services.llm.extract_skills_llm import parse_cv


class MockChatOpenAI:
    response = (
        '{"name":"Jane Doe","email":"jane@example.com","phone":null,'
        '"skills":["Python","SQL"],"education":["B.S. Computer Science"],'
        '"experience_years":5}'
    )
    arguments = None

    def __init__(self, **kwargs):
        MockChatOpenAI.arguments = kwargs

    def predict(self, prompt):
        return MockChatOpenAI.response


def test_llm_parsing_returns_validated_resume(monkeypatch):
    monkeypatch.setattr(langchain_openai, "ChatOpenAI", MockChatOpenAI)

    result = parse_cv(
        "Jane Doe is experienced with Python and SQL.",
        api_key="test-key",
        model=LLMModel.GPT_4O_MINI,
        timeout_seconds=12,
    )

    assert result.name == "Jane Doe"
    assert result.skills == ["Python", "SQL"]
    assert result.experience_years == 5
    assert MockChatOpenAI.arguments["model"] == "gpt-4o-mini"
    assert MockChatOpenAI.arguments["request_timeout"] == 12
    assert MockChatOpenAI.arguments["max_retries"] == 0


def test_llm_parsing_fails_explicitly_for_invalid_json(monkeypatch):
    monkeypatch.setattr(langchain_openai, "ChatOpenAI", MockChatOpenAI)
    MockChatOpenAI.response = "This is not JSON"

    with pytest.raises(LLMServiceError, match="invalid structured data"):
        parse_cv(
            "Resume text",
            api_key="test-key",
            model=LLMModel.GPT_4O_MINI,
            timeout_seconds=12,
        )

    MockChatOpenAI.response = (
        '{"name":"Jane Doe","email":"jane@example.com","phone":null,'
        '"skills":["Python","SQL"],"education":["B.S. Computer Science"],'
        '"experience_years":5}'
    )
