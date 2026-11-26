from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException

from pr_reviewer.config import Settings
from pr_reviewer.schemas import ReviewRequest, ReviewResult
from pr_reviewer.services.reviewer import (
    ReviewConfigurationError,
    ReviewerService,
    ReviewProviderError,
    ReviewProviderTimeout,
    ReviewResponseError,
)

app = FastAPI(title="PR Reviewer AI", version="0.1.0")


def get_reviewer_service() -> ReviewerService:
    return ReviewerService(Settings.from_env())


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/reviews", response_model=ReviewResult)
async def create_review(
    request: ReviewRequest,
    reviewer: Annotated[ReviewerService, Depends(get_reviewer_service)],
) -> ReviewResult:
    try:
        return await reviewer.review_diff(request.diff)
    except ReviewConfigurationError as error:
        raise HTTPException(
            status_code=503,
            detail="AI review is not configured. Set AI_API_KEY in the local .env file.",
        ) from error
    except ReviewProviderTimeout as error:
        raise HTTPException(
            status_code=504,
            detail="The AI provider timed out. Please try again.",
        ) from error
    except ReviewProviderError as error:
        raise HTTPException(
            status_code=502,
            detail="The AI provider could not complete the review.",
        ) from error
    except ReviewResponseError as error:
        raise HTTPException(
            status_code=502,
            detail="The AI provider returned a review in an invalid format.",
        ) from error
