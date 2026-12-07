from typing import Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import NodeInput, WorldInput

TYPE_TITLE_MAX = 25
TYPE_DESC_MAX = 70
KEYWORD_MAX_ITEMS = 3
KEYWORD_MAX = 12
GAP_COMMENT_MAX = 50
ONE_LINER_MAX = 90


class ReportWorldInput(BaseModel):
    world: WorldInput
    nodes: list[NodeInput] = Field(min_length=1, description="해당 세계에 속한 노드 목록")
    chosen_satisfaction: Optional[int] = Field(
        default=None, ge=0, le=10, description="세계 최종 결과의 현실 만족도 (없으면 null)"
    )
    parallel_satisfaction: Optional[int] = Field(
        default=None, ge=0, le=10, description="세계 최종 결과의 평행세계 만족도 (없으면 null)"
    )


class DecisionReportRequest(BaseModel):
    year: int = Field(ge=2000, le=2100)
    month: int = Field(ge=1, le=12)
    worlds: list[ReportWorldInput] = Field(min_length=1, description="해당 연/월에 회고가 완료된 세계 목록")
    locale: str = "ko-KR"

    @model_validator(mode="after")
    def must_have_retrospect(self):
        has_retrospect = any(
            node.retrospect is not None
            for w in self.worlds
            for node in w.nodes
        )
        if not has_retrospect:
            raise ValueError("at least one node with retrospect is required")
        return self


class TypeBlock(BaseModel):
    title: str = Field(max_length=TYPE_TITLE_MAX)
    description: str = Field(max_length=TYPE_DESC_MAX)
    keywords: list[str] = Field(max_length=KEYWORD_MAX_ITEMS)


class SatisfactionBlock(BaseModel):
    expected_avg: float
    actual_avg: float
    gap: float = Field(description="expected_avg - actual_avg (양수면 기대가 더 높음)")
    comment: str = Field(max_length=GAP_COMMENT_MAX)


class TopValueItem(BaseModel):
    name: str
    count: int


class WorryHitBlock(BaseModel):
    total: int
    happened: int


class ChooseAgainBlock(BaseModel):
    total: int
    same: int


class DecisionReportResponse(BaseModel):
    request_id: str
    type: TypeBlock
    satisfaction: SatisfactionBlock
    top_values: list[TopValueItem]
    worry_hit: WorryHitBlock
    choose_again: ChooseAgainBlock
    one_liner: str = Field(max_length=ONE_LINER_MAX)
    model: str = Field(description="<provider>/<model-name>")
    generated_at: int = Field(description="epoch ms")


# --- AI 출력 검증용 스키마 ---

class WorryJudgment(BaseModel):
    node_id: int = Field(description="입력에 주어진 node_id 그대로 반환")
    happened: bool = Field(description="걱정했던 점(worry)이 실제 어려움(hardship)으로 일어났으면 true, 아니면 false")


class DecisionReportDraft(BaseModel):
    type_title: str = Field(
        description=f"이번 달 선택 성향을 나타내는 별명 (예: '성장을 따라가는 탐험가'). {TYPE_TITLE_MAX}자 이내"
    )
    type_description: str = Field(
        description=f"선택 유형을 설명하는 한 문장. {TYPE_DESC_MAX}자 이내"
    )
    type_keywords: list[str] = Field(
        description=f"선택 성향을 대표하는 핵심 키워드 정확히 3개 ('#' 기호 제외, 각 {KEYWORD_MAX}자 이내)",
        json_schema_extra={"maxItems": KEYWORD_MAX_ITEMS},
    )
    gap_comment: str = Field(
        description=f"가장 만족도 차이가 컸던 세계 제목을 언급하며 차이가 컸음을 알려주는 한 문장 (예: \"'취업 vs 대학원' 선택에서 차이가 컸어요.\"). {GAP_COMMENT_MAX}자 이내"
    )
    worry_judgments: list[WorryJudgment] = Field(
        description="worry_targets에 전달된 각 노드별 걱정 적중 여부 판정 목록"
    )
    one_liner: str = Field(
        description=f"이번 달 회고 데이터를 종합해 다음 선택에 도움이 될 따뜻한 AI 한 마디 (1~2문장). {ONE_LINER_MAX}자 이내"
    )