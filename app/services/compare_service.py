"""API 1 비즈니스 로직.

흐름: 프롬프트 만들기 -> AI 호출 (형식 위반이면 1회 재생성, 전체 25초 제한)
      -> 글자 수 자르기 -> 응답 조립
"""

import asyncio
import logging
import time

from app.core.config import Settings
from app.core.errors import AppError, ErrorCode
from app.core.text import clip, clip_list
from app.llm.base import (
    LLMClient,
    LLMOutputError,
    LLMProviderError,
    LLMRateLimitError,
    LLMResult,
)
from app.prompts.compare import SYSTEM_PROMPT, build_user_prompt
from app.schemas.compare import (
    HEADLINE_MAX,
    INSIGHT_MAX,
    POINT_MAX,
    POINTS_MAX_ITEMS,
    CompareDraft,
    CompareDraftWithoutParallel,
    CompareRequest,
    CompareResponse,
    ExpectVsRealBlock,
    ExpectVsRealDraft,
    ParallelBlock,
    ParallelDraft,
)

logger = logging.getLogger("ifme.compare")

MAX_ATTEMPTS = 2  # 명세: 검증 실패 시 1회 재생성


async def create_compare_summary(
    req: CompareRequest, *, llm: LLMClient, request_id: str, settings: Settings
) -> CompareResponse:
    has_parallel = req.other is not None
    # other가 없으면 parallel 자체를 만들지 않도록 다른 스키마를 쓴다.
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

    # 요청 본문은 남기지 않고 request_id, 토큰 수만 로그에 남긴다. (소요 시간은 미들웨어가 남김)
    logger.info("compare_summary request_id=%s model=%s tokens=%s", request_id, result.model, result.total_tokens)

    draft = result.data
    return CompareResponse(
        request_id=request_id,
        expect_vs_real=_fit_expect_vs_real(draft.expect_vs_real),
        parallel=_fit_parallel(draft.parallel) if has_parallel else None,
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


def _fit_expect_vs_real(draft: ExpectVsRealDraft) -> ExpectVsRealBlock:
    return ExpectVsRealBlock(
        headline=clip(draft.headline, HEADLINE_MAX),
        expect_points=clip_list(draft.expect_points, POINTS_MAX_ITEMS, POINT_MAX),
        real_points=clip_list(draft.real_points, POINTS_MAX_ITEMS, POINT_MAX),
        insight=clip(draft.insight, INSIGHT_MAX),
    )


def _fit_parallel(draft: ParallelDraft) -> ParallelBlock:
    return ParallelBlock(
        headline=clip(draft.headline, HEADLINE_MAX),
        real_points=clip_list(draft.real_points, POINTS_MAX_ITEMS, POINT_MAX),
        parallel_points=clip_list(draft.parallel_points, POINTS_MAX_ITEMS, POINT_MAX),
        insight=clip(draft.insight, INSIGHT_MAX),
    )
