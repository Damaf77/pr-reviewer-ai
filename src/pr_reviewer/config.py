import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True, slots=True)
class Settings:
    ai_api_key: str | None
    ai_base_url: str
    ai_model: str
    ai_timeout_seconds: float = 45.0
    max_diff_chars: int = 30_000

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            ai_api_key=os.getenv("AI_API_KEY") or None,
            ai_base_url=os.getenv("AI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
            ai_model=os.getenv("AI_MODEL", "gpt-4o-mini"),
        )
