import asyncio
import logging
import time

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.core.text import clip
from app.llm.base import (
    LLMClient,
    LLMOutputError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResult,
)
from app.prompts.compare import build_user_prompt
from app.prompts.world_summary import SYSTEM_PROMPT
from app.schemas.compare import CompareRequest
from app.schemas.world_summary import (
    AI_SUMMARY_MAX,
    DETAIL_MAX,
    LABEL_MAX,
    SUMMARY_MAX,
    TAG_MAX,
    TAGS_COUNT,
    ParallelCard,
    PathBlock,
    PathDraft,
    WorldSummaryDraft,
    WorldSummaryDraftWithoutParallel,
    WorldSummaryResponse,
)

logger = logging.getLogger("ifme.world_summary")

MAX_ATTEMPTS = 3  # 글자 수 초과, 너무 짧음, 문장 끊김 등 검증 실패 시 최대 2회 재생성


async def create_world_summary(
    req: CompareRequest, *, llm: LLMClient, request_id: str, settings: Settings
) -> WorldSummaryResponse:
    has_parallel = req.other is not None
    schema = WorldSummaryDraft if has_parallel else WorldSummaryDraftWithoutParallel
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

    logger.info("world_summary request_id=%s model=%s tokens=%s", request_id, result.model, result.total_tokens)

    draft = result.data  # 정상 결과는 이미 글자 수 이내. 아래 clip은 만일을 위한 안전장치
    parallel_card = None
    if has_parallel:
        parallel_card = ParallelCard(
            chosen_path=_fit_path(draft.chosen_path),
            other_path=_fit_path(draft.other_path),
        )

    return WorldSummaryResponse(
        request_id=request_id,
        expect_summary=clip(draft.expect_summary, SUMMARY_MAX),
        worry_summary=clip(draft.worry_summary, SUMMARY_MAX),
        ai_summary=clip(draft.ai_summary, AI_SUMMARY_MAX),
        parallel_card=parallel_card,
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
            logger.warning("world_summary request_id=%s invalid AI output, regenerating", request_id)
    raise AssertionError("unreachable")


def _fit_path(draft: PathDraft) -> PathBlock:
    bullets = [clip(draft.label, LABEL_MAX), clip(draft.detail, DETAIL_MAX)]
    tags = [clip(t.replace("#", "").replace(" ", ""), TAG_MAX) for t in draft.tags]
    return PathBlock(
        bullets=bullets,
        tags=[t for t in tags if t][:TAGS_COUNT],
    )