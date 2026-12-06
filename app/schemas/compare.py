from typing import Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import NodeInput, WorldInput

HEADLINE_MAX = 40
POINTS_MAX_ITEMS = 4
POINT_MAX = 20
INSIGHT_MAX = 80

class CompareRequest(BaseModel):
    world: WorldInput
    chosen: NodeInput = Field(description="고른 노드. retrospect 필수")
    other: Optional[NodeInput] = Field(default=None, description="고르지 않은 형제 노드. 없으면 null")
    locale: str = "ko-KR"

    @model_validator(mode="after")
    def chosen_must_have_retrospect(self):
        if self.chosen.retrospect is None:
            raise ValueError("chosen.retrospect is required")
        return self


class ExpectVsRealBlock(BaseModel):
    headline: str = Field(max_length=HEADLINE_MAX)
    expect_points: list[str] = Field(max_length=POINTS_MAX_ITEMS)
    real_points: list[str] = Field(max_length=POINTS_MAX_ITEMS)
    insight: str = Field(max_length=INSIGHT_MAX)


class ParallelBlock(BaseModel):
    headline: str = Field(max_length=HEADLINE_MAX)
    real_points: list[str] = Field(max_length=POINTS_MAX_ITEMS)
    parallel_points: list[str] = Field(max_length=POINTS_MAX_ITEMS)
    insight: str = Field(max_length=INSIGHT_MAX)


class CompareResponse(BaseModel):
    request_id: str
    expect_vs_real: ExpectVsRealBlock
    parallel: Optional[ParallelBlock] = Field(description="other가 null이면 null")
    model: str = Field(description="<provider>/<model-name>")
    generated_at: int = Field(description="epoch ms")

def _points(desc: str):
    return Field(description=desc, json_schema_extra={"maxItems": POINTS_MAX_ITEMS})


class ExpectVsRealDraft(BaseModel):
    headline: str = Field(
        description=f"선택 전 예상과 실제 회고를 비교한 한 문장 요약. {HEADLINE_MAX}자 이내"
    )
    expect_points: list[str] = _points(
        f"선택 전에 기대하거나 걱정한 핵심. 0~{POINTS_MAX_ITEMS}개, 각 {POINT_MAX}자 이내 명사형 구"
    )
    real_points: list[str] = _points(
        f"회고에서 실제로 얻은 것과 어려웠던 점. 0~{POINTS_MAX_ITEMS}개, 각 {POINT_MAX}자 이내 명사형 구"
    )
    insight: str = Field(
        description=f"예상한 가치와 실제로 얻은 가치를 비교한 설명. {INSIGHT_MAX}자 이내"
    )


class ParallelDraft(BaseModel):
    headline: str = Field(
        description=f"고르지 않은 길을 갔다면 어땠을지 추정형으로 쓴 한 문장 요약. {HEADLINE_MAX}자 이내"
    )
    real_points: list[str] = _points(
        f"고른 길에서 실제로 얻은 것. 0~{POINTS_MAX_ITEMS}개, 각 {POINT_MAX}자 이내 명사형 구"
    )
    parallel_points: list[str] = _points(
        f"고르지 않은 길의 기대와 걱정에서 뽑은 핵심. 0~{POINTS_MAX_ITEMS}개, 각 {POINT_MAX}자 이내 명사형 구"
    )
    insight: str = Field(
        description=f"지금 선택과 다른 길이 각각 어떤 가치를 더 채워줬을지 추정형으로 쓴 설명. {INSIGHT_MAX}자 이내"
    )


class CompareDraft(BaseModel):
    """other가 있을 때: 두 탭 모두 생성"""

    expect_vs_real: ExpectVsRealDraft
    parallel: ParallelDraft


class CompareDraftWithoutParallel(BaseModel):
    """other가 null일 때: 예상 vs 현실 탭만 생성"""

    expect_vs_real: ExpectVsRealDraft
