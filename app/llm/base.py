from dataclasses import dataclass
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass
class LLMResult(Generic[T]):
    data: T
    model: str
    total_tokens: int | None


class LLMOutputError(Exception):
    """AI 응답이 비었거나 스키마에 맞지 않음. 서비스에서 1회 재생성한다."""


class LLMRateLimitError(Exception):
    """제공사 호출 한도 초과 (HTTP 429)."""

    def __init__(self, retry_after: int | None = None):
        super().__init__("rate limited")
        self.retry_after = retry_after


class LLMProviderError(Exception):
    """제공사 쪽 오류 (5xx, 잘못된 모델 이름, 네트워크 오류 등)."""


class LLMClient(Protocol):
    async def generate_json(
        self, *, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> LLMResult[T]:
        """schema 형식의 JSON을 강제로 생성하고 검증해서 돌려준다."""
        ...
