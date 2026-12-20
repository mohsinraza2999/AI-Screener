import json
from typing import List

from app.core.logger import get_logger
from app.model.schemas import CandidateResult, LLMModel, ParsedResume
from app.services.llm.errors import LLMServiceError
from app.services.llm.prompt_templates import get_ranking_prompt

logger = get_logger(__name__)


def get_llm_response(
    candidates: List[CandidateResult],
    api_key: str,
    job_description: ParsedResume,
    model: LLMModel,
    timeout_seconds: int,
) -> str:
    from langchain_openai import ChatOpenAI

    try:
        llm = ChatOpenAI(
            model=model.value,
            openai_api_key=api_key,
            temperature=0,
            request_timeout=timeout_seconds,
            max_retries=0,
        )
        prompt = get_ranking_prompt(
            json.dumps([candidate.dict() for candidate in candidates]),
            json.dumps(job_description.dict()),
        )
        return llm.predict(prompt)
    except Exception as exc:
        logger.exception("LLM candidate ranking failed")
        raise LLMServiceError("LLM candidate ranking failed.") from exc
