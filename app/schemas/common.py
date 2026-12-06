from typing import Literal, Optional

from pydantic import BaseModel, Field


class RetrospectInput(BaseModel):
    values: list[str] = Field(description="실제로 얻은 가치 (기타 입력값 포함)")
    gain: str = Field(default="", description="얻은 것")
    hardship: str = Field(default="", description="어려웠던 점")
    satisfaction: int = Field(ge=0, le=10, description="실제 만족도 0~10")
    updated_at: int = Field(description="epoch ms")


class NodeInput(BaseModel):
    node_id: int
    parent_node_id: Optional[int] = Field(description="메인 노드면 null")
    depth: int = Field(ge=1, description="메인 노드 1부터 시작")
    title: str = Field(description="선택지 이름")
    values: list[str] = Field(default_factory=list, description="지향 가치")
    expect: str = Field(default="", description="기대하는 점. 줄바꿈으로 여러 항목 구분")
    worry: str = Field(default="", description="걱정되는 점. 줄바꿈으로 여러 항목 구분")
    satisfaction: int = Field(ge=0, le=10, description="예상 만족도 0~10")
    selected: bool = Field(description="사용자가 이 노드를 골랐는지")
    selected_at: Optional[int] = Field(default=None, description="epoch ms")
    retrospect: Optional[RetrospectInput] = Field(default=None, description="회고가 없으면 null")


class WorldInput(BaseModel):
    world_id: int = Field(description="앱 로컬 id. 서버는 로그와 캐시 키로만 사용")
    title: str
    choice1: str
    choice2: str
    period_value: int
    period_unit: Literal["일", "주", "개월", "년"]
    created_at: int = Field(description="epoch ms")
    finished: bool


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    request_id: str
    error: ErrorDetail


ERROR_RESPONSES = {
    401: {"model": ErrorResponse, "description": "UNAUTHORIZED: API 키 없음/틀림"},
    422: {"model": ErrorResponse, "description": "INVALID_INPUT: 스키마 위반"},
    429: {"model": ErrorResponse, "description": "RATE_LIMITED: 호출 한도 초과 (Retry-After 헤더 포함)"},
    502: {"model": ErrorResponse, "description": "AI_PROVIDER_ERROR: 외부 AI 오류 또는 응답 형식 위반"},
    504: {"model": ErrorResponse, "description": "AI_TIMEOUT: 25초 안에 생성 못 함"},
}
