import spacy
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from app.services.nlp import get_skills
from app.services.nlp.extract_skills import parse_cv


def build_test_nlp():
    nlp = spacy.blank("en")
    ruler = nlp.add_pipe("entity_ruler")
    ruler.add_patterns(
        [
            {"label": "PERSON", "pattern": [{"LOWER": "jane"}, {"LOWER": "doe"}]},
            {"label": "SKILL", "pattern": [{"LOWER": "python"}]},
            {"label": "SKILL", "pattern": [{"LOWER": "sql"}]},
        ]
    )
    return nlp


def test_extracts_contact_skills_education_and_experience():
    nlp = build_test_nlp()
    resume = (
        "Jane Doe\nEmail: jane@example.com\nPhone: +1 555 123 4567\n"
        "B.S. Computer Science\nPython and SQL developer with 5 years experience"
    )

    extracted = parse_cv(resume, nlp)

    assert extracted.name == "Jane Doe"
    assert extracted.email == "jane@example.com"
    assert extracted.phone == "+1 555 123 4567"
    assert extracted.skills == ["Python", "SQL"]
    assert extracted.education == ["B.S. Computer Science"]
    assert extracted.experience_years == 5


def test_empty_resume_returns_empty_values():
    extracted = parse_cv("", build_test_nlp())

    assert extracted.name is None
    assert extracted.email is None
    assert extracted.phone is None
    assert extracted.skills == []
    assert extracted.education == []
    assert extracted.experience_years == 0


def test_skill_patterns_resolve_from_module_directory(monkeypatch):
    class FakeRuler:
        def from_disk(self, path):
            self.path = path

    class FakeNLP:
        def __init__(self):
            self.ruler = FakeRuler()

        def add_pipe(self, name, after):
            assert name == "entity_ruler"
            assert after == "parser"
            return self.ruler

    fake_nlp = FakeNLP()
    monkeypatch.setattr(get_skills.spacy, "load", lambda model: fake_nlp)

    assert get_skills.load_nlp_model() is fake_nlp
    assert fake_nlp.ruler.path.is_absolute()
    assert fake_nlp.ruler.path.name == "jz_skill_patterns.jsonl"
