import os
from dataclasses import dataclass
from urllib.parse import urlsplit

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True, slots=True)
class Settings:
    ai_api_key: str | None
    ai_base_url: str
    ai_model: str
    app_api_key: str | None = None
    redis_broker_url: str = "redis://localhost:6379/0"
    redis_result_backend: str = "redis://localhost:6379/1"
    ai_timeout_seconds: float = 45.0
    ai_max_output_tokens: int = 3_000
    max_diff_chars: int = 150_000
    review_chunk_chars: int = 12_000
    review_chunk_concurrency: int = 3

    def __post_init__(self) -> None:
        if self.app_api_key and len(self.app_api_key.strip()) < 32:
            raise ValueError("APP_API_KEY must contain at least 32 characters.")
        if self.ai_timeout_seconds <= 0:
            raise ValueError("AI_TIMEOUT_SECONDS must be greater than zero.")
        if self.ai_max_output_tokens <= 0:
            raise ValueError("AI_MAX_OUTPUT_TOKENS must be greater than zero.")
        if self.max_diff_chars <= 0:
            raise ValueError("MAX_DIFF_CHARS must be greater than zero.")
        if self.review_chunk_chars < 256:
            raise ValueError("REVIEW_CHUNK_CHARS must be at least 256.")
        if self.review_chunk_concurrency <= 0:
            raise ValueError("REVIEW_CHUNK_CONCURRENCY must be greater than zero.")
        ai_url = urlsplit(self.ai_base_url)
        if ai_url.scheme not in {"http", "https"} or not ai_url.netloc:
            raise ValueError("AI_BASE_URL must use HTTP or HTTPS.")
        if not self.ai_model.strip():
            raise ValueError("AI_MODEL must not be empty.")
        for redis_url in (self.redis_broker_url, self.redis_result_backend):
            redis_parts = urlsplit(redis_url)
            if redis_parts.scheme not in {"redis", "rediss"} or not redis_parts.netloc:
                raise ValueError("Redis URLs must use redis:// or rediss://.")

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            ai_api_key=os.getenv("AI_API_KEY") or None,
            ai_base_url=os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            ai_model=os.getenv("AI_MODEL", "gpt-4o-mini"),
            app_api_key=os.getenv("APP_API_KEY") or None,
            redis_broker_url=os.getenv("REDIS_BROKER_URL", "redis://localhost:6379/0"),
            redis_result_backend=os.getenv(
                "REDIS_RESULT_BACKEND",
                "redis://localhost:6379/1",
            ),
            ai_timeout_seconds=float(os.getenv("AI_TIMEOUT_SECONDS", "45")),
            ai_max_output_tokens=int(os.getenv("AI_MAX_OUTPUT_TOKENS", "3000")),
            max_diff_chars=int(os.getenv("MAX_DIFF_CHARS", "150000")),
            review_chunk_chars=int(os.getenv("REVIEW_CHUNK_CHARS", "12000")),
            review_chunk_concurrency=int(os.getenv("REVIEW_CHUNK_CONCURRENCY", "3")),
        )
