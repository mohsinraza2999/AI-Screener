from pathlib import Path

from pydantic import BaseSettings, PositiveInt


class Settings(BaseSettings):
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    MAX_CV_FILES: PositiveInt = 10
    MAX_CV_SIZE_BYTES: PositiveInt = 10 * 1024 * 1024
    MAX_RESUME_TEXT_CHARS: PositiveInt = 50000
    MAX_LLM_INPUT_CHARS: PositiveInt = 20000
    MAX_MESSAGE_CHARS: PositiveInt = 20000
    LLM_MAX_CONCURRENCY: PositiveInt = 3
    LLM_REQUEST_TIMEOUT_SECONDS: PositiveInt = 30
    LLM_BATCH_TIMEOUT_SECONDS: PositiveInt = 125

    class Config:
        env_file = str(Path(__file__).resolve().parents[2] / ".env")


settings = Settings()
