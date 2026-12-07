from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.dependencies import get_llm_client, get_request_id, verify_app_api_key
from app.llm.base import LLMClient
from app.schemas.common import ERROR_RESPONSES
from app.schemas.decision_report import DecisionReportRequest, DecisionReportResponse
from app.services.decision_report_service import create_decision_report

router = APIRouter(prefix="/v1/ai", tags=["AI"], dependencies=[Depends(verify_app_api_key)])


@router.post(
    "/decision-report",
    response_model=DecisionReportResponse,
    responses=ERROR_RESPONSES,
    summary="월간 의사결정 리포트 생성",
    description="특정 연/월에 회고가 완료된 세계 목록을 받아 서버 집계 수치와 AI 분석 코멘트를 합친 리포트를 돌려준다.",
)
async def decision_report(
    req: DecisionReportRequest,
    request_id: Annotated[str, Depends(get_request_id)],
    llm: Annotated[LLMClient, Depends(get_llm_client)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> DecisionReportResponse:
    return await create_decision_report(req, llm=llm, request_id=request_id, settings=settings)