import logging
from enum import StrEnum
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("ifme.errors")


class ErrorCode(StrEnum):
    UNAUTHORIZED = "UNAUTHORIZED"  # 401: API 키 없음/틀림
    INVALID_INPUT = "INVALID_INPUT"  # 422: 스키마 위반 등
    RATE_LIMITED = "RATE_LIMITED"  # 429: 호출 한도 초과
    AI_PROVIDER_ERROR = "AI_PROVIDER_ERROR"  # 502: 외부 AI 오류, 응답 형식 위반
    AI_TIMEOUT = "AI_TIMEOUT"  # 504: 25초 안에 생성 못 함
    NOT_FOUND = "NOT_FOUND"  # 404: 없는 경로 (명세 외, 형식 통일용)
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"  # 405 (명세 외, 형식 통일용)
    INTERNAL_ERROR = "INTERNAL_ERROR"  # 500: 예상하지 못한 서버 오류 (명세 외)


class AppError(Exception):

    def __init__(
        self,
        status_code: int,
        code: ErrorCode,
        message: str,
        headers: dict[str, str] | None = None,
    ):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers


def get_request_id_from(request: Request) -> str:
    return getattr(request.state, "request_id", None) or str(uuid4())


def error_response(
    request: Request,
    status_code: int,
    code: ErrorCode,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    request_id = get_request_id_from(request)
    return JSONResponse(
        status_code=status_code,
        content={"request_id": request_id, "error": {"code": code, "message": message}},
        headers={**(headers or {}), "X-Request-Id": request_id},
    )


def _validation_message(exc: RequestValidationError) -> str:
    parts = []
    for err in exc.errors()[:3]:
        if err.get("type") == "json_invalid":
            parts.append("request body is not valid JSON")
            continue
        loc = ".".join(str(p) for p in err.get("loc", ()) if p != "body")
        parts.append(f"{loc}: {err.get('msg', 'invalid')}" if loc else err.get("msg", "invalid"))
    return "; ".join(parts) or "invalid request"


_HTTP_CODE_MAP = {
    401: ErrorCode.UNAUTHORIZED,
    404: ErrorCode.NOT_FOUND,
    405: ErrorCode.METHOD_NOT_ALLOWED,
    422: ErrorCode.INVALID_INPUT,
}


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        return error_response(request, exc.status_code, exc.code, exc.message, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        return error_response(request, 422, ErrorCode.INVALID_INPUT, _validation_message(exc))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        code = _HTTP_CODE_MAP.get(exc.status_code, ErrorCode.INTERNAL_ERROR)
        return error_response(request, exc.status_code, code, str(exc.detail))

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("unexpected error request_id=%s", get_request_id_from(request))
        return error_response(request, 500, ErrorCode.INTERNAL_ERROR, "internal server error")
