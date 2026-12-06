from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.dependencies import get_llm_client, get_request_id, verify_app_api_key
from app.llm.base import LLMClient
from app.schemas.common import ERROR_RESPONSES
from app.schemas.compare import CompareRequest, CompareResponse
from app.services.compare_service import create_compare_summary

router = APIRouter(prefix="/v1/ai", tags=["AI"], dependencies=[Depends(verify_app_api_key)])


@router.post(
    "/compare-summary",
    response_model=CompareResponse,
    responses=ERROR_RESPONSES,
    summary="비교 노드 AI 요약",
    description="한 갈림길에서 고른 노드와 고르지 않은 노드를 받아, 비교 화면 두 탭에 띄울 짧은 요약을 돌려준다.",
)
async def compare_summary(
    req: CompareRequest,
    request_id: Annotated[str, Depends(get_request_id)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> CompareResponse:
    return await create_compare_summary(req, llm=llm, request_id=request_id, settings=settings)
