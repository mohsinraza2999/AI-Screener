import json

from app.core.logger import get_logger
from app.model.schemas import LLMModel, ParsedResume
from app.services.llm.errors import LLMServiceError
from app.services.llm.prompt_templates import get_parsing_prompt

logger = get_logger(__name__)


def parse_cv(
    cv_text: str,
    api_key: str,
    model: LLMModel,
    timeout_seconds: int,
) -> ParsedResume:
    from langchain_openai import ChatOpenAI

    try:
        llm = ChatOpenAI(
            model=model.value,
            openai_api_key=api_key,
            temperature=0,
            request_timeout=timeout_seconds,
            max_retries=0,
        )
        response = llm.predict(get_parsing_prompt(cv_text))
        return ParsedResume.parse_obj(json.loads(response))
    except Exception as exc:
        logger.exception("LLM resume parsing failed")
        raise LLMServiceError("LLM resume parsing failed or returned invalid structured data.") from exc
