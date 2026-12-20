from typing import Optional

from spacy.language import Language
from spacy.tokens import Doc

from app.model.schemas import ParsedResume
from app.services.nlp.get_skills import parse_resume


def parse_cv(resume: str, nlp: Language, doc: Optional[Doc] = None) -> ParsedResume:
    parsed_doc = doc if doc is not None else nlp(resume)
    return parse_resume(resume, parsed_doc)
