from concurrent.futures import Executor, TimeoutError as FuturesTimeoutError
from functools import partial
from typing import List, Optional, Sequence

import numpy as np
from fastapi import UploadFile
from sklearn.metrics.pairwise import cosine_similarity
from spacy.language import Language

from app.core.config import settings
from app.core.logger import logger
from app.model.schemas import (
    CandidateResult,
    LLMModel,
    ParsedResume,
    ParserType,
    ScreeningResponse,
)
from app.services.get_data import ResumeDocument, read_data
from app.services.llm.errors import LLMServiceError
from app.services.llm.extract_skills_llm import parse_cv as llm_extract
from app.services.llm.llm_ranking import get_llm_response
from app.services.nlp.embeddings import TextEncoder, encode_texts
from app.services.nlp.extract_skills import parse_cv as nlp_extract


class ScreeningInputError(ValueError):
    pass


class Screener:
    def __init__(
        self,
        nlp: Language,
        embedding_model: TextEncoder,
        llm_executor: Executor,
    ) -> None:
        self.nlp = nlp
        self.embedding_model = embedding_model
        self.llm_executor = llm_executor

    def screen_candidates(
        self,
        message: str,
        parser: ParserType,
        api_key: Optional[str],
        llm_model: LLMModel,
        files: Sequence[UploadFile],
    ) -> ScreeningResponse:
        logger.info("Starting candidate screening")
        if len(files) > settings.MAX_CV_FILES:
            raise ScreeningInputError(
                f"Upload no more than {settings.MAX_CV_FILES} resumes at a time."
            )
        documents = read_data(
            files,
            settings.MAX_CV_SIZE_BYTES,
            settings.MAX_RESUME_TEXT_CHARS,
        )
        texts = [message] + [document.content for document in documents]
        if parser == ParserType.LLM and any(
            len(text) > settings.MAX_LLM_INPUT_CHARS for text in texts
        ):
            raise ScreeningInputError(
                "LLM parsing is limited to "
                f"{settings.MAX_LLM_INPUT_CHARS} characters per document."
            )
        parsed_docs = list(self.nlp.pipe(texts, batch_size=16))
        nlp_profiles = [
            nlp_extract(text, self.nlp, parsed_doc)
            for text, parsed_doc in zip(texts, parsed_docs)
        ]

        if parser == ParserType.LLM:
            if not api_key:
                raise ScreeningInputError("An API key is required when using LLM parsing.")
            profiles = self._parse_with_llm(texts, nlp_profiles, api_key, llm_model)
        else:
            profiles = nlp_profiles

        embeddings = encode_texts(self.embedding_model, texts)
        if embeddings.ndim != 2 or embeddings.shape[0] != len(texts):
            raise RuntimeError("The embedding model returned an invalid embedding batch.")
        if not np.isfinite(embeddings).all():
            raise RuntimeError("The embedding model returned non-finite values.")

        similarities = cosine_similarity(embeddings[1:], embeddings[:1]).reshape(-1)
        job_profile = profiles[0]
        results = [
            self._build_candidate_result(
                document=document,
                profile=profile,
                job_profile=job_profile,
                semantic_score=float(similarities[index]),
            )
            for index, (document, profile) in enumerate(zip(documents, profiles[1:]))
        ]
        results.sort(key=lambda result: result.final_score, reverse=True)

        summary = "Screening complete."
        if api_key:
            ranking = self.llm_executor.submit(
                get_llm_response,
                results[:5],
                api_key,
                job_profile,
                llm_model,
                settings.LLM_REQUEST_TIMEOUT_SECONDS,
            )
            try:
                summary = ranking.result(
                    timeout=settings.LLM_REQUEST_TIMEOUT_SECONDS + 5
                )
            except FuturesTimeoutError as exc:
                ranking.cancel()
                raise LLMServiceError(
                    "LLM ranking exceeded the configured time limit."
                ) from exc

        logger.info("Screening complete; returning %d candidates", len(results))
        return ScreeningResponse(results=results, summary=summary)

    def _parse_with_llm(
        self,
        texts: List[str],
        nlp_profiles: List[ParsedResume],
        api_key: str,
        model: LLMModel,
    ) -> List[ParsedResume]:
        parse_one = partial(
            llm_extract,
            api_key=api_key,
            model=model,
            timeout_seconds=settings.LLM_REQUEST_TIMEOUT_SECONDS,
        )
        try:
            llm_profiles = list(
                self.llm_executor.map(
                    parse_one,
                    texts,
                    timeout=settings.LLM_BATCH_TIMEOUT_SECONDS,
                )
            )
        except FuturesTimeoutError as exc:
            raise LLMServiceError("LLM parsing exceeded the configured time limit.") from exc

        return [
            llm_profile.copy(
                update={
                    "name": nlp_profile.name or llm_profile.name,
                    "email": nlp_profile.email or llm_profile.email,
                    "phone": nlp_profile.phone or llm_profile.phone,
                }
            )
            for llm_profile, nlp_profile in zip(llm_profiles, nlp_profiles)
        ]

    @staticmethod
    def _build_candidate_result(
        document: ResumeDocument,
        profile: ParsedResume,
        job_profile: ParsedResume,
        semantic_score: float,
    ) -> CandidateResult:
        skill_score = Screener._compute_skill_overlap(
            profile.skills,
            job_profile.skills,
        )
        experience_score = Screener._compute_experience_score(
            profile.experience_years,
            job_profile.experience_years,
        )
        final_score = (
            0.4 * skill_score
            + 0.4 * semantic_score
            + 0.2 * experience_score
        )
        return CandidateResult(
            candidate_id=document.filename,
            name=profile.name,
            email=profile.email,
            phone=profile.phone,
            skills=profile.skills,
            education=profile.education,
            experience_years=profile.experience_years,
            skill_score=skill_score,
            semantic_score=semantic_score,
            experience_score=experience_score,
            final_score=final_score,
        )

    @staticmethod
    def _compute_skill_overlap(cv_skills: List[str], jd_skills: List[str]) -> float:
        required_skills = {skill.casefold() for skill in jd_skills}
        if not required_skills:
            return 0.0
        candidate_skills = {skill.casefold() for skill in cv_skills}
        return len(candidate_skills.intersection(required_skills)) / len(required_skills)

    @staticmethod
    def _compute_experience_score(cv_years: float, jd_required: float) -> float:
        if jd_required <= 0:
            return 1.0
        return min(max(cv_years, 0.0) / jd_required, 1.0)
