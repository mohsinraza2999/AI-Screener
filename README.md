# AI Candidate Screener

AI-powered resume screening that extracts candidate contact details, skills,
education, and experience, then ranks uploaded resumes against a job description.

## Run with Docker Compose

From the repository root:

```bash
docker compose up --build
```

Open the UI at `http://localhost:8080`. The FastAPI backend and API docs are
available at `http://localhost:8000` and `http://localhost:8000/docs`.

Stop the services with `Ctrl+C`, or run `docker compose down` in another shell.

## Run locally

Use Python 3.9 or 3.11 and install the pinned packages:

```bash
python -m pip install -r requirements.txt
python -m uvicorn app.api.main:app --reload
```

Open `http://localhost:8000`. The spaCy model is installed from the pinned wheel
in `requirements.txt`. The sentence-transformer model is loaded once during
application startup and may be downloaded from Hugging Face the first time it
is used.

## Screening

Upload between 1 and 10 PDF or DOCX resumes (up to 10 MiB and 50,000 extracted
characters each) and enter a job description of at most 20,000 characters.
Local NLP parsing does not require an API key. OpenAI parsing is limited to
20,000 characters per document. OpenAI parsing or an additional LLM ranking
summary requires an API key; supported models are `gpt-4o-mini` and `gpt-4o`.

`POST /screen-candidate` accepts multipart form fields `message`, `parser`,
`llm`, and optional `api_key`, plus one or more `cv` files. Successful requests
return a consistent response:

```json
{
  "results": [
    {
      "candidate_id": "resume.pdf",
      "name": "Jane Doe",
      "email": "jane@example.com",
      "phone": "+1 555 123 4567",
      "skills": ["Python"],
      "education": ["B.S. Computer Science"],
      "experience_years": 5,
      "skill_score": 1.0,
      "semantic_score": 0.82,
      "experience_score": 1.0,
      "final_score": 0.928
    }
  ],
  "summary": "Screening complete."
}
```

Invalid uploads and form values return a client error with a `detail` message.
LLM provider failures return a gateway error rather than silently falling back
to empty parsed data.

## Tests

```bash
python -m pytest -q
```
