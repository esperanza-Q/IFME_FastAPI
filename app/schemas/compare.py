from typing import Optional

from pydantic import BaseModel, Field, model_validator

from app.schemas.common import NodeInput, WorldInput

ITEMS_MAX = 4
ITEM_MAX_CHARS = 12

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


class Card(BaseModel):
    """카드 한 장. 앱이 각 항목 앞에 글머리 기호를 붙인다."""

    good: list[str] = Field(max_length=ITEMS_MAX, description=f"★ 좋은 점. 0~{ITEMS_MAX}개, 각 {ITEM_MAX_CHARS}자 이내")
    bad: list[str] = Field(max_length=ITEMS_MAX, description=f"! 아쉬운 점. 0~{ITEMS_MAX}개, 각 {ITEM_MAX_CHARS}자 이내")


class ExpectVsReal(BaseModel):
    """'예상 vs 현실' 탭"""

    expect: Card = Field(description="고른 노드의 선택 전 예상 (good: 기대, bad: 걱정)")
    real: Card = Field(description="고른 노드의 회고 (good: 얻은 것, bad: 어려웠던 점)")


class RealVsParallel(BaseModel):
    """'현실 vs 평행세계' 탭"""

    real: Card = Field(description="expect_vs_real.real과 같은 값")
    parallel: Card = Field(description="고르지 않은 노드의 선택 전 예상 (good: 기대, bad: 걱정)")


class CompareResponse(BaseModel):
    request_id: str
    expect_vs_real: ExpectVsReal
    parallel: Optional[RealVsParallel] = Field(description="other가 null이면 null")
    model: str = Field(description="<provider>/<model-name>")
    generated_at: int = Field(description="epoch ms")

def _items(desc: str):
    return Field(
        description=f"{desc}. 최대 {ITEMS_MAX}개, 각 {ITEM_MAX_CHARS}자 이내의 명사형 짧은 구",
        json_schema_extra={"maxItems": ITEMS_MAX},
    )


class CardDraft(BaseModel):
    good: list[str] = _items("같은 카드의 good_source만 근거로 만든 좋은 점")
    bad: list[str] = _items("같은 카드의 bad_source만 근거로 만든 아쉬운 점")

class CompareDraft(BaseModel):
    expect: CardDraft
    real: CardDraft
    parallel: CardDraft


class CompareDraftWithoutParallel(BaseModel):
    expect: CardDraft
    real: CardDraft
