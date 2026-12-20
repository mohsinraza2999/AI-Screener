from concurrent.futures import ThreadPoolExecutor
import threading
import time

import numpy as np
import pytest
import spacy

from app.core.config import settings
from app.model.schemas import LLMModel, ParsedResume
from app.services import screening
from app.services.llm.errors import LLMServiceError
from app.services.screening import Screener


class EmptyEncoder:
    def encode(self, sentences, **kwargs):
        return np.empty((len(sentences), 0))


def build_screener(executor):
    return Screener(spacy.blank("en"), EmptyEncoder(), executor)


def test_llm_resume_parsing_uses_bounded_concurrency(monkeypatch):
    lock = threading.Lock()
    start_barrier = threading.Barrier(2)
    active = 0
    peak_active = 0

    def fake_parse(text, api_key, model, timeout_seconds):
        nonlocal active, peak_active
        with lock:
            active += 1
            peak_active = max(peak_active, active)
        start_barrier.wait(timeout=2)
        time.sleep(0.02)
        with lock:
            active -= 1
        return ParsedResume(skills=[text])

    monkeypatch.setattr(screening, "llm_extract", fake_parse)
    with ThreadPoolExecutor(max_workers=2) as executor:
        profiles = build_screener(executor)._parse_with_llm(
            ["job", "resume-1", "resume-2", "resume-3"],
            [ParsedResume() for _ in range(4)],
            "test-key",
            LLMModel.GPT_4O_MINI,
        )

    assert peak_active == 2
    assert [profile.skills[0] for profile in profiles] == [
        "job",
        "resume-1",
        "resume-2",
        "resume-3",
    ]


def test_llm_resume_parsing_times_out(monkeypatch):
    def slow_parse(text, api_key, model, timeout_seconds):
        time.sleep(0.05)
        return ParsedResume()

    monkeypatch.setattr(screening, "llm_extract", slow_parse)
    monkeypatch.setattr(settings, "LLM_BATCH_TIMEOUT_SECONDS", 0.001)

    with ThreadPoolExecutor(max_workers=1) as executor:
        with pytest.raises(LLMServiceError, match="time limit"):
            build_screener(executor)._parse_with_llm(
                ["resume"],
                [ParsedResume()],
                "test-key",
                LLMModel.GPT_4O_MINI,
            )
