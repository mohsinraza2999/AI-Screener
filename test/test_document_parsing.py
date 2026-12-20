from io import BytesIO

import pytest
from fastapi import UploadFile

from app.services import get_data
from app.services.get_data import DocumentParsingError, read_data


def upload(filename, content):
    return UploadFile(filename=filename, file=BytesIO(content))


def test_docx_reader_returns_docx2txt_text(monkeypatch):
    monkeypatch.setattr(get_data.docx2txt, "process", lambda file_obj: "Extracted resume text")

    documents = read_data(
        [upload("resume.docx", b"docx bytes")],
        max_file_size_bytes=100,
        max_text_chars=100,
    )

    assert documents[0].filename == "resume.docx"
    assert documents[0].content == "Extracted resume text"


def test_pdf_reader_returns_extracted_text(monkeypatch):
    class Page:
        def extract_text(self):
            return "Candidate profile"

    class Reader:
        is_encrypted = False
        pages = [Page()]

    monkeypatch.setattr(get_data, "PdfReader", lambda source: Reader())

    documents = read_data(
        [upload("resume.pdf", b"%PDF-1.7")],
        max_file_size_bytes=100,
        max_text_chars=100,
    )

    assert documents[0].content == "Candidate profile"


def test_rejects_unsupported_and_oversized_files():
    with pytest.raises(DocumentParsingError, match="Unsupported file type"):
        read_data(
            [upload("resume.txt", b"content")],
            max_file_size_bytes=100,
            max_text_chars=100,
        )

    with pytest.raises(DocumentParsingError, match="file-size limit"):
        read_data(
            [upload("resume.docx", b"12345")],
            max_file_size_bytes=4,
            max_text_chars=100,
        )


def test_rejects_parse_failures_and_empty_text(monkeypatch):
    def raise_parse_error(file_obj):
        raise ValueError("invalid archive")

    monkeypatch.setattr(get_data.docx2txt, "process", raise_parse_error)
    with pytest.raises(DocumentParsingError, match="Unable to parse DOCX"):
        read_data(
            [upload("resume.docx", b"invalid")],
            max_file_size_bytes=100,
            max_text_chars=100,
        )

    monkeypatch.setattr(get_data.docx2txt, "process", lambda file_obj: "  ")
    with pytest.raises(DocumentParsingError, match="No readable text"):
        read_data(
            [upload("resume.docx", b"valid archive")],
            max_file_size_bytes=100,
            max_text_chars=100,
        )


def test_rejects_extracted_text_above_configured_limit(monkeypatch):
    monkeypatch.setattr(get_data.docx2txt, "process", lambda file_obj: "too long")

    with pytest.raises(DocumentParsingError, match="character limit"):
        read_data(
            [upload("resume.docx", b"docx bytes")],
            max_file_size_bytes=100,
            max_text_chars=4,
        )
