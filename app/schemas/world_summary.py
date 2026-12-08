from typing import Optional

from pydantic import BaseModel, Field, field_validator

SUMMARY_MIN = 40
SUMMARY_MAX = 83
AI_SUMMARY_MAX = 55
LABEL_MAX = 25
DETAIL_MAX = 54
TAGS_COUNT = 3
TAG_MAX = 5


def _normalize(text: str) -> str:
    return " ".join(text.split())


# ---- 응답 ----
class PathBlock(BaseModel):
    bullets: list[str] = Field(min_length=2, max_length=2, description="[작은 문장, 큰 문장]")
    tags: list[str] = Field(min_length=TAGS_COUNT, max_length=TAGS_COUNT, description="# 없이 3개")


class ParallelCard(BaseModel):
    chosen_path: PathBlock
    other_path: PathBlock


class WorldSummaryResponse(BaseModel):
    request_id: str
    expect_summary: str = Field(max_length=SUMMARY_MAX)
    worry_summary: str = Field(max_length=SUMMARY_MAX)
    ai_summary: str = Field(max_length=AI_SUMMARY_MAX)
    parallel_card: Optional[ParallelCard] = Field(description="other가 null이면 null")
    model: str = Field(description="<provider>/<model-name>")
    generated_at: int = Field(description="epoch ms")


# ---- AI 출력용 ----
class PathDraft(BaseModel):
    label: str = Field(
        description=(
            f"현재 진행 상태나 직업 등을 나타내는 짧은 말. {LABEL_MAX}자 이내. "
            "입력에서 찾기 어려우면 기록의 핵심을 짧게 요약. 음슴체, '~중', 또는 명사로 끝낼 것"
        )
    )
    detail: str = Field(
        description=f"그 길에서 무엇을 하는지 요약한 한 문장. {DETAIL_MAX}자 이내. 음슴체, '~중', 또는 명사로 끝낼 것"
    )
    tags: list[str] = Field(
        description=f"해시태그 {TAGS_COUNT}개. '#' 없이, 공백 없이, 각 {TAG_MAX}자 이내 명사",
        json_schema_extra={"minItems": TAGS_COUNT, "maxItems": TAGS_COUNT},
    )

    @field_validator("label", "detail")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not _normalize(v):
            raise ValueError("must not be blank")
        return v

    @field_validator("tags")
    @classmethod
    def _enough_tags(cls, v: list[str]) -> list[str]:
        cleaned = [t.replace("#", "").replace(" ", "") for t in v]
        cleaned = [t for t in cleaned if t]
        if len(cleaned) < TAGS_COUNT:
            raise ValueError(f"need {TAGS_COUNT} tags")
        return cleaned


class _SummaryDraftBase(BaseModel):
    expect_summary: str = Field(
        max_length=SUMMARY_MAX,
        description=f"기대했던 점과 실제 성과를 비교한 문장. '~했습니다'로 끝냄. 공백 포함 {SUMMARY_MIN}~{SUMMARY_MAX}자"
    )
    worry_summary: str = Field(
        max_length=SUMMARY_MAX,
        description=f"걱정했던 점과 실제 문제를 비교한 문장. '~했습니다'로 끝냄. 공백 포함 {SUMMARY_MIN}~{SUMMARY_MAX}자"
    )
    ai_summary: str = Field(
        max_length=AI_SUMMARY_MAX,
        description=f"선택 전체를 요약한 한 문장. '~했습니다' 계열로 끝냄. 공백 포함 {AI_SUMMARY_MAX}자 이내"
    )

    @field_validator("expect_summary", "worry_summary")
    @classmethod
    def _min_len(cls, v: str) -> str:
        if len(_normalize(v)) < SUMMARY_MIN:
            raise ValueError(f"must be at least {SUMMARY_MIN} chars")
        return v

    @field_validator("expect_summary", "worry_summary", "ai_summary")
    @classmethod
    def _complete_sentence(cls, v: str) -> str:
        # 글자 수에 맞추려다 문장이 중간에 끊긴 결과는 다시 생성하게 한다
        if not _normalize(v).rstrip(".").endswith("다"):
            raise ValueError("sentence must end with '다'")
        return v


class WorldSummaryDraft(_SummaryDraftBase):
    """other가 있을 때: 두 카드 모두 생성"""

    chosen_path: PathDraft
    other_path: PathDraft


class WorldSummaryDraftWithoutParallel(_SummaryDraftBase):
    """other가 null일 때: 카드 1만 생성"""