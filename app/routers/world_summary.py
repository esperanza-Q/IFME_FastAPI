from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.dependencies import get_llm_client, get_request_id, verify_app_api_key
from app.llm.base import LLMClient
from app.schemas.common import ERROR_RESPONSES
from app.schemas.compare import CompareRequest
from app.schemas.world_summary import WorldSummaryResponse
from app.services.world_summary_service import create_world_summary

router = APIRouter(prefix="/v1/ai", tags=["AI"], dependencies=[Depends(verify_app_api_key)])


@router.post(
    "/world-summary",
    response_model=WorldSummaryResponse,
    responses=ERROR_RESPONSES,
    summary="월드 비교 카드 AI 요약",
    description="고른 노드와 고르지 않은 노드를 받아, 예상 vs 현실 카드와 선택한 길 vs 선택하지 않은 길 카드에 들어갈 문장을 돌려준다.",
)
async def world_summary(
    req: CompareRequest,
    request_id: Annotated[str, Depends(get_request_id)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> WorldSummaryResponse:
    return await create_world_summary(req, llm=llm, request_id=request_id, settings=settings)