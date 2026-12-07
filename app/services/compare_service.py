import asyncio
import logging
import time

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.core.text import clip_items
from app.llm.base import (
    LLMClient,
    LLMOutputError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResult,
)
from app.prompts.compare import SYSTEM_PROMPT, build_user_prompt
from app.schemas.compare import (
    ITEM_MAX_CHARS,
    ITEMS_MAX,
    Card,
    CardDraft,
    CompareDraft,
    CompareDraftWithoutParallel,
    CompareRequest,
    CompareResponse,
    ExpectVsReal,
    RealVsParallel,
)

logger = logging.getLogger("ifme.compare")

MAX_ATTEMPTS = 2

async def create_compare_summary(
    req: CompareRequest, *, llm: LLMClient, request_id: str, settings: Settings
) -> CompareResponse:
    has_parallel = req.other is not None
    schema = CompareDraft if has_parallel else CompareDraftWithoutParallel
    user_prompt = build_user_prompt(req)

    try:
        result = await asyncio.wait_for(
            _generate_with_retry(llm, user_prompt, schema, request_id),
            timeout=settings.llm_timeout_seconds,
        )
    except TimeoutError:
        raise AppError(
            504, ErrorCode.AI_TIMEOUT,
            f"AI did not respond within {settings.llm_timeout_seconds:g}s",
        )
    except LLMRateLimitError as e:
        retry_after = e.retry_after or settings.rate_limit_retry_after_seconds
        raise AppError(
            429, ErrorCode.RATE_LIMITED, "AI rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        )
    except LLMOutputError:
        raise AppError(502, ErrorCode.AI_PROVIDER_ERROR, "AI response did not match the schema")
    except LLMProviderError:
        raise AppError(502, ErrorCode.AI_PROVIDER_ERROR, "AI provider error")

    logger.info("compare_summary request_id=%s model=%s tokens=%s", request_id, result.model, result.total_tokens)

    draft = result.data
    real = _fit_card(draft.real)
    return CompareResponse(
        request_id=request_id,
        expect_vs_real=ExpectVsReal(expect=_fit_card(draft.expect), real=real),
        parallel=RealVsParallel(real=real, parallel=_fit_card(draft.parallel)) if has_parallel else None,
        model=result.model,
        generated_at=int(time.time() * 1000),
    )


async def _generate_with_retry(llm: LLMClient, user_prompt: str, schema, request_id: str) -> LLMResult:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await llm.generate_json(
                system_prompt=SYSTEM_PROMPT, user_prompt=user_prompt, schema=schema
            )
        except LLMOutputError:
            if attempt == MAX_ATTEMPTS:
                raise
            logger.warning("compare_summary request_id=%s invalid AI output, regenerating", request_id)
    raise AssertionError("unreachable")


def _fit_card(draft: CardDraft) -> Card:
    return Card(
        good=clip_items(draft.good, ITEMS_MAX, ITEM_MAX_CHARS),
        bad=clip_items(draft.bad, ITEMS_MAX, ITEM_MAX_CHARS),
    )
