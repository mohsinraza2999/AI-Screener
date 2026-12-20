from enum import Enum
from typing import List, Optional

from pydantic import BaseModel, Field


class ParserType(str, Enum):
    NLP = "nlp"
    LLM = "llm"


class LLMModel(str, Enum):
    GPT_4O_MINI = "gpt-4o-mini"
    GPT_4O = "gpt-4o"


class ParsedResume(BaseModel):
    name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    skills: List[str] = Field(default_factory=list)
    education: List[str] = Field(default_factory=list)
    experience_years: float = Field(default=0.0, ge=0)


class CandidateResult(ParsedResume):
    candidate_id: str
    skill_score: float
    semantic_score: float
    experience_score: float
    final_score: float


class ScreeningResponse(BaseModel):
    results: List[CandidateResult]
    summary: str
