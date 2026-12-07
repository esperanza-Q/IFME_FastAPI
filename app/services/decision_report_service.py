"""API 4 의사결정 리포트 비즈니스 로직.

흐름: 서버 집계(만족도 평균/격차, 가치 TOP4, 다시 선택한다면)
      -> AI 1회 호출(유형/설명/키워드, 차이 코멘트, 걱정 적중 판정, AI 한 마디)
      -> 걱정 적중 합산 및 글자 수 자르기 -> 응답 조립
"""

import asyncio
from collections import Counter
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
from app.prompts.decision_report import SYSTEM_PROMPT, build_user_prompt
from app.schemas.common import NodeInput
from app.schemas.decision_report import (
    GAP_COMMENT_MAX,
    KEYWORD_MAX,
    KEYWORD_MAX_ITEMS,
    ONE_LINER_MAX,
    TYPE_DESC_MAX,
    TYPE_TITLE_MAX,
    ChooseAgainBlock,
    DecisionReportDraft,
    DecisionReportRequest,
    DecisionReportResponse,
    SatisfactionBlock,
    TopValueItem,
    TypeBlock,
    WorryHitBlock,
)

logger = logging.getLogger("ifme.decision_report")

MAX_ATTEMPTS = 3

# 구글 서버 쪽 일시 오류(과부하 등). 잘못된 모델명(404)이나 요청 오류(400)는 재시도해도 소용없다.
_TRANSIENT_MARKERS = (" 500 ", " 503 ", " 504 ", "UNAVAILABLE", "INTERNAL", "DEADLINE_EXCEEDED")


def _is_transient(e: LLMProviderError) -> bool:
    return any(marker in f" {e} " for marker in _TRANSIENT_MARKERS)


async def _generate_with_retry(llm: LLMClient, user_prompt: str, request_id: str) -> LLMResult:
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return await llm.generate_json(
                system_prompt=SYSTEM_PROMPT,
                user_prompt=user_prompt,
                schema=DecisionReportDraft,
            )
        except LLMOutputError:
            if attempt == MAX_ATTEMPTS:
                raise
            logger.warning("decision_report request_id=%s invalid AI output, regenerating", request_id)
        except LLMProviderError as e:
            if not _is_transient(e) or attempt == MAX_ATTEMPTS:
                raise
            logger.warning(
                "decision_report request_id=%s transient provider error, retrying (%s/%s): %s",
                request_id, attempt, MAX_ATTEMPTS, e,
            )
            await asyncio.sleep(2 * attempt)
    raise AssertionError("unreachable")


async def create_decision_report(
    req: DecisionReportRequest, *, llm: LLMClient, request_id: str, settings: Settings
) -> DecisionReportResponse:
    # 1. 서버 자체 계산 (AI 숫자 환각 방지)
    retro_nodes: list[NodeInput] = [
        node
        for w in req.worlds
        for node in w.nodes
        if node.retrospect is not None
    ]

    expected_avg = round(sum(n.satisfaction for n in retro_nodes) / len(retro_nodes), 1)
    actual_avg = round(sum(n.retrospect.satisfaction for n in retro_nodes) / len(retro_nodes), 1)
    gap = round(expected_avg - actual_avg, 1)

    max_gap_world_title = _find_max_gap_world_title(req)
    top_values = _calc_top_values(retro_nodes)
    choose_again = _calc_choose_again(req)

    worry_nodes = [n for n in retro_nodes if n.worry.strip()]
    worry_targets = [
        {
            "node_id": n.node_id,
            "title": n.title,
            "worry": n.worry.strip(),
            "hardship": n.retrospect.hardship.strip(),
        }
        for n in worry_nodes
    ]

    # 2. AI 1회 호출 (문장 생성 + 걱정 적중 판정)
    user_prompt = build_user_prompt(
        req,
        top_values=top_values,
        expected_avg=expected_avg,
        actual_avg=actual_avg,
        max_gap_world_title=max_gap_world_title,
        worry_targets=worry_targets,
        choose_again_same=choose_again.same,
        choose_again_total=choose_again.total,
    )

    try:
        result = await asyncio.wait_for(
            _generate_with_retry(llm, user_prompt, request_id),
            timeout=settings.llm_timeout_seconds,
        )
    except TimeoutError:
        logger.warning("decision_report request_id=%s timeout", request_id)
        raise AppError(
            504,
            ErrorCode.AI_TIMEOUT,
            f"AI did not respond within {settings.llm_timeout_seconds:g}s",
        )
    except LLMRateLimitError as e:
        logger.warning("decision_report request_id=%s rate limited: %s", request_id, e)
        retry_after = e.retry_after or settings.rate_limit_retry_after_seconds
        raise AppError(
            429,
            ErrorCode.RATE_LIMITED,
            "AI rate limit exceeded",
            headers={"Retry-After": str(retry_after)},
        ) from e
    except LLMOutputError as e:
        logger.error("decision_report request_id=%s output error: %s", request_id, e, exc_info=True)
        raise AppError(502, ErrorCode.AI_PROVIDER_ERROR, "AI response did not match the schema") from e
    except LLMProviderError as e:
        logger.exception("decision_report request_id=%s provider error: %s", request_id, e)
        raise AppError(502, ErrorCode.AI_PROVIDER_ERROR, "AI provider error") from e
    logger.info(
        "decision_report request_id=%s model=%s tokens=%s",
        request_id,
        result.model,
        result.total_tokens,
    )

    # 3. 걱정 적중 집계 (누락된 node_id는 False 처리)
    draft: DecisionReportDraft = result.data
    judgment_map = {item.node_id: item.happened for item in draft.worry_judgments}
    happened_count = sum(1 for n in worry_nodes if judgment_map.get(n.node_id, False))

    clean_keywords = [kw.lstrip("#").strip() for kw in draft.type_keywords if kw.lstrip("#").strip()]

    return DecisionReportResponse(
        request_id=request_id,
        type=TypeBlock(
            title=clip(draft.type_title, TYPE_TITLE_MAX),
            description=clip(draft.type_description, TYPE_DESC_MAX),
            keywords=clip_list(clean_keywords, KEYWORD_MAX_ITEMS, KEYWORD_MAX),
        ),
        satisfaction=SatisfactionBlock(
            expected_avg=expected_avg,
            actual_avg=actual_avg,
            gap=gap,
            comment=clip(draft.gap_comment, GAP_COMMENT_MAX),
        ),
        top_values=top_values,
        worry_hit=WorryHitBlock(
            total=len(worry_nodes),
            happened=happened_count,
        ),
        choose_again=choose_again,
        one_liner=clip(draft.one_liner, ONE_LINER_MAX),
        model=result.model,
        generated_at=int(time.time() * 1000),
    )


def _find_max_gap_world_title(req: DecisionReportRequest) -> str:
    best_title = req.worlds[0].world.title
    best_diff = -1.0
    for w in req.worlds:
        r_nodes = [n for n in w.nodes if n.retrospect is not None]
        if not r_nodes:
            continue
        w_exp = sum(n.satisfaction for n in r_nodes) / len(r_nodes)
        w_act = sum(n.retrospect.satisfaction for n in r_nodes) / len(r_nodes)
        diff = abs(w_exp - w_act)
        if diff > best_diff:
            best_diff = diff
            best_title = w.world.title
    return best_title


def _calc_top_values(retro_nodes: list[NodeInput]) -> list[TopValueItem]:
    counter: Counter[str] = Counter()
    for n in retro_nodes:
        for val in n.values:
            cleaned = val.strip()
            if cleaned:
                counter[cleaned] += 1
    return [TopValueItem(name=name, count=count) for name, count in counter.most_common(4)]


def _calc_choose_again(req: DecisionReportRequest) -> ChooseAgainBlock:
    # 회고가 있는 세계만 대상으로 total/same을 같은 기준으로 센다
    worlds = [w for w in req.worlds if any(n.retrospect is not None for n in w.nodes)]
    same = 0
    for w in worlds:
        if w.chosen_satisfaction is not None and w.parallel_satisfaction is not None:
            if w.chosen_satisfaction >= w.parallel_satisfaction:
                same += 1
        else:
            r_nodes = [n for n in w.nodes if n.retrospect is not None]
            w_exp = sum(n.satisfaction for n in r_nodes) / len(r_nodes)
            w_act = sum(n.retrospect.satisfaction for n in r_nodes) / len(r_nodes)
            if w_act >= w_exp:
                same += 1
    return ChooseAgainBlock(total=len(worlds), same=same)