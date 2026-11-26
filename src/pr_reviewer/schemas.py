from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_DIFF_CHARS = 150_000


class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diff: str = Field(min_length=1, max_length=MAX_DIFF_CHARS)

    @field_validator("diff")
    @classmethod
    def diff_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Diff must contain code changes.")
        return value


class ReviewFinding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    file_path: str = Field(min_length=1, max_length=500)
    line: int | None = Field(default=None, ge=1)
    severity: Literal["critical", "high", "medium", "low"]
    title: str = Field(min_length=1, max_length=200)
    explanation: str = Field(min_length=1, max_length=2_000)
    suggestion: str = Field(min_length=1, max_length=2_000)


class ReviewResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=1_000)
    findings: list[ReviewFinding] = Field(max_length=100)


class ReviewJob(BaseModel):
    model_config = ConfigDict(extra="forbid")

    review_id: str = Field(min_length=1, max_length=100)
    status: Literal["queued", "running", "completed", "failed"]
    result: ReviewResult | None = None
    error: str | None = None
