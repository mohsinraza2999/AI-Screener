from dataclasses import dataclass
from io import BytesIO
from typing import List, Sequence

import docx2txt
from fastapi import UploadFile
from pypdf import PdfReader


class DocumentParsingError(ValueError):
    pass


@dataclass(frozen=True)
class ResumeDocument:
    filename: str
    content: str


def read_pdf(content: bytes, filename: str) -> str:
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise DocumentParsingError(f"{filename} is encrypted and cannot be parsed.")
        text = "\n".join(page.extract_text() or "" for page in reader.pages).strip()
    except DocumentParsingError:
        raise
    except Exception as exc:
        raise DocumentParsingError(f"Unable to parse PDF file: {filename}.") from exc

    if not text:
        raise DocumentParsingError(f"No readable text was found in {filename}.")
    return text


def read_docx(content: bytes, filename: str) -> str:
    try:
        text = (docx2txt.process(BytesIO(content)) or "").strip()
    except Exception as exc:
        raise DocumentParsingError(f"Unable to parse DOCX file: {filename}.") from exc

    if not text:
        raise DocumentParsingError(f"No readable text was found in {filename}.")
    return text


def read_data(
    files: Sequence[UploadFile],
    max_file_size_bytes: int,
    max_text_chars: int,
) -> List[ResumeDocument]:
    documents = []

    for upload in files:
        filename = upload.filename or ""
        extension = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
        if extension not in {"pdf", "docx"}:
            raise DocumentParsingError(
                f"Unsupported file type for {filename or 'uploaded file'}; upload PDF or DOCX files."
            )

        if upload.size is not None and upload.size > max_file_size_bytes:
            raise DocumentParsingError(
                f"{filename} exceeds the {max_file_size_bytes // (1024 * 1024)} MB file-size limit."
            )

        content = upload.file.read(max_file_size_bytes + 1)
        if len(content) > max_file_size_bytes:
            raise DocumentParsingError(
                f"{filename} exceeds the {max_file_size_bytes // (1024 * 1024)} MB file-size limit."
            )

        if extension == "pdf":
            text = read_pdf(content, filename)
        else:
            text = read_docx(content, filename)
        if len(text) > max_text_chars:
            raise DocumentParsingError(
                f"Extracted text from {filename} exceeds the {max_text_chars}-character limit."
            )
        documents.append(ResumeDocument(filename=filename, content=text))

    if not documents:
        raise DocumentParsingError("Upload at least one PDF or DOCX resume.")
    return documents
