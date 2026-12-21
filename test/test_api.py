from io import BytesIO
import re
from types import SimpleNamespace
from xml.sax.saxutils import escape
import zipfile
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
import numpy as np
from fastapi.testclient import TestClient

from app.api import main
from app.core.config import settings


class FakeDoc:
    def __init__(self, text):
        self.text = text
        self.ents = []
        name = re.search(r"\bJane Doe\b", text)
        if name:
            self.ents.append(SimpleNamespace(text=name.group(0), label_="PERSON"))
        for skill in ("Python", "SQL"):
            if re.search(rf"\b{skill}\b", text, re.IGNORECASE):
                self.ents.append(SimpleNamespace(text=skill, label_="SKILL"))


class FakeNLP:
    def pipe(self, texts, batch_size=16):
        return [FakeDoc(text) for text in texts]


class FakeEncoder:
    def __init__(self):
        self.batches = []

    def encode(self, sentences, **kwargs):
        self.batches.append(list(sentences))
        return np.asarray([[len(text), 1.0] for text in sentences], dtype=float)


def make_docx(text):
    paragraphs = "".join(
        f'<w:p><w:r><w:t xml:space="preserve">{escape(line)}</w:t></w:r></w:p>'
        for line in text.splitlines()
    )
    document = (
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body>{paragraphs}</w:body></w:document>"
    )
    output = BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("word/document.xml", document)
    return output.getvalue()


def configured_client(monkeypatch):
    nlp_loads = []
    encoder_loads = []
    encoders = []

    def fake_encoder_loader(model_name):
        encoder_loads.append(model_name)
        encoder = FakeEncoder()
        encoders.append(encoder)
        return encoder

    monkeypatch.setattr(main, "load_nlp_model", lambda: nlp_loads.append(True) or FakeNLP())
    monkeypatch.setattr(main, "load_embedding_model", fake_encoder_loader)
    return TestClient(main.create_app()), nlp_loads, encoder_loads, encoders


def test_screen_candidate_returns_typed_results_and_loads_models_once(monkeypatch):
    client, nlp_loads, encoder_loads, encoders = configured_client(monkeypatch)
    resume = (
        "Jane Doe\nEmail: jane@example.com\nPhone: +1 555 123 4567\n"
        "B.S. Computer Science\nPython SQL 5 years experience"
    )
    form = {
        "message": "Python SQL engineer with 3 years experience",
        "parser": "nlp",
        "llm": "gpt-4o-mini",
    }

    with client:
        assert client.get("/").status_code == 200
        response = client.post(
            "/screen-candidate",
            data=form,
            files={
                "cv": (
                    "jane.docx",
                    make_docx(resume),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert response.status_code == 200
        payload = response.json()

        assert set(payload) == {"results", "summary"}
        assert payload["summary"] == "Screening complete."
        assert len(payload["results"]) == 1
        candidate = payload["results"][0]
        assert candidate["candidate_id"] == "jane.docx"
        assert candidate["name"] == "Jane Doe"
        assert candidate["email"] == "jane@example.com"
        assert candidate["phone"] == "+1 555 123 4567"
        assert candidate["education"] == ["B.S. Computer Science"]
        assert candidate["experience_years"] == 5
        assert candidate["skills"] == ["Python", "SQL"]

        assert client.get("/health").status_code == 200

    assert len(nlp_loads) == 1
    assert encoder_loads == ["all-MiniLM-L6-v2"]
    assert len(encoders[0].batches) == 1
    assert len(encoders[0].batches[0]) == 2


def test_screen_candidate_rejects_unsupported_and_unparseable_documents(monkeypatch):
    client, _, _, _ = configured_client(monkeypatch)
    form = {
        "message": "Python engineer",
        "parser": "nlp",
        "llm": "gpt-4o-mini",
    }

    with client:
        unsupported = client.post(
            "/screen-candidate",
            data=form,
            files={"cv": ("resume.txt", b"not a resume", "text/plain")},
        )
        assert unsupported.status_code == 422
        assert "Unsupported file type" in unsupported.json()["detail"]

        malformed = client.post(
            "/screen-candidate",
            data=form,
            files={"cv": ("resume.docx", b"not a DOCX", "application/octet-stream")},
        )
        assert malformed.status_code == 422
        assert "Unable to parse DOCX" in malformed.json()["detail"]


def test_screen_candidate_validates_parser_and_llm_key(monkeypatch):
    client, _, _, _ = configured_client(monkeypatch)
    resume = make_docx("Jane Doe Python")

    with client:
        invalid_parser = client.post(
            "/screen-candidate",
            data={"message": "Engineer", "parser": "invalid", "llm": "gpt-4o-mini"},
            files={"cv": ("resume.docx", resume)},
        )
        assert invalid_parser.status_code == 422

        missing_key = client.post(
            "/screen-candidate",
            data={"message": "Engineer", "parser": "llm", "llm": "gpt-4o-mini"},
            files={"cv": ("resume.docx", resume)},
        )
        assert missing_key.status_code == 422
        assert "API key is required" in missing_key.json()["detail"]

        whitespace_key = client.post(
            "/screen-candidate",
            data={
                "message": "Engineer",
                "parser": "llm",
                "llm": "gpt-4o-mini",
                "api_key": "   ",
            },
            files={"cv": ("resume.docx", resume)},
        )
        assert whitespace_key.status_code == 422


def test_screen_candidate_bounds_llm_input_length(monkeypatch):
    client, _, _, _ = configured_client(monkeypatch)
    monkeypatch.setattr(settings, "MAX_LLM_INPUT_CHARS", 8)

    with client:
        response = client.post(
            "/screen-candidate",
            data={
                "message": "Engineer",
                "parser": "llm",
                "llm": "gpt-4o-mini",
                "api_key": "test-key",
            },
            files={"cv": ("resume.docx", make_docx("Jane Doe Python"))},
        )

    assert response.status_code == 422
    assert "limited to 8 characters" in response.json()["detail"]
