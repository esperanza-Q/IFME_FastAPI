import secrets
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.errors import AppError, ErrorCode, get_request_id_from
from app.llm.base import LLMClient
from app.llm.gemini import GeminiClient

bearer_scheme = HTTPBearer(auto_error=False, description="APP_API_KEY 값을 입력")


def verify_app_api_key(
    settings: Annotated[Settings, Depends(get_settings)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> None:
    if credentials is None or not secrets.compare_digest(
        credentials.credentials.encode(), settings.app_api_key.encode()
    ):
        raise AppError(401, ErrorCode.UNAUTHORIZED, "invalid or missing API key")


def get_request_id(
    request: Request,
    x_request_id: Annotated[
        str | None, Header(description="앱이 보내는 UUID. 없으면 서버가 만든다")
    ] = None,
) -> str:
    return get_request_id_from(request)


@lru_cache
def get_llm_client() -> LLMClient:
    settings = get_settings()
    return GeminiClient(
        api_key=settings.gemini_api_key,
        model=settings.gemini_model,
        thinking_level=settings.gemini_thinking_level,
    )
