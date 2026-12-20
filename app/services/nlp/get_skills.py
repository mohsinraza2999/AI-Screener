import re
from pathlib import Path
from typing import List, Optional

import spacy
from spacy.language import Language
from spacy.tokens import Doc

from app.model.schemas import ParsedResume


PHONE_REG = re.compile(r"[\+\(]?[1-9][0-9 .\-\(\)]{8,}[0-9]")
EMAIL_REG = re.compile(r"[a-z0-9\.\-+_]+@[a-z0-9\.\-+_]+\.[a-z]+", re.IGNORECASE)
EDUCATION_REG = re.compile(
    r"(?<!\w)(?:b\.?\s?e\.?|b\.?s\.?|b\.?tech|m\.?tech|m\.?s\.?|m\.?b\.?a\.?|"
    r"ph\.?d|bachelor(?:'s)?|master(?:'s)?|associate(?:'s)?|ssc|hsc|cbse|icse)(?!\w)",
    re.IGNORECASE,
)
EXPERIENCE_REG = re.compile(r"(\d+(?:\.\d+)?)\+?\s*(?:years?|yrs?)\b", re.IGNORECASE)


def load_nlp_model() -> Language:
    nlp = spacy.load("en_core_web_sm")
    ruler = nlp.add_pipe("entity_ruler", after="parser")
    pattern_path = Path(__file__).with_name("jz_skill_patterns.jsonl")
    try:
        ruler.from_disk(pattern_path)
    except Exception as exc:
        raise RuntimeError(f"Unable to load skill patterns from {pattern_path}") from exc
    return nlp


def extract_education(text: str) -> List[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and EDUCATION_REG.search(line)
    ]


def get_skill(doc: Doc) -> List[str]:
    return sorted({entity.text.strip() for entity in doc.ents if entity.label_ == "SKILL"})


def extract_experience_years(resume: str) -> float:
    years = [float(value) for value in EXPERIENCE_REG.findall(resume)]
    return max(years, default=0.0)


def extract_phone_number(resume_text: str) -> Optional[str]:
    match = PHONE_REG.search(resume_text)
    return match.group(0).strip() if match else None


def extract_emails(resume_text: str) -> Optional[str]:
    match = EMAIL_REG.search(resume_text)
    return match.group(0) if match else None


def extract_name(doc: Doc) -> Optional[str]:
    return next((entity.text for entity in doc.ents if entity.label_ == "PERSON"), None)


def parse_resume(resume_text: str, doc: Doc) -> ParsedResume:
    return ParsedResume(
        name=extract_name(doc),
        email=extract_emails(resume_text),
        phone=extract_phone_number(resume_text),
        skills=get_skill(doc),
        education=extract_education(resume_text),
        experience_years=extract_experience_years(resume_text),
    )
