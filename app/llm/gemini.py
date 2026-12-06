import logging
import math

from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from app.llm.base import LLMOutputError, LLMProviderError, LLMRateLimitError, LLMResult, T

logger = logging.getLogger("ifme.llm.gemini")


class GeminiClient:
    provider = "google"

    def __init__(self, api_key: str, model: str, thinking_level: str = ""):
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._thinking_config = (
            types.ThinkingConfig(thinking_level=thinking_level.upper()) if thinking_level else None
        )

    async def generate_json(
        self, *, system_prompt: str, user_prompt: str, schema: type[T]
    ) -> LLMResult[T]:
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            response_json_schema=schema.model_json_schema(),
            thinking_config=self._thinking_config,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )

        try:
            response = await self._client.aio.models.generate_content(
                model=self._model, contents=user_prompt, config=config
            )
        except errors.APIError as e:
            if e.code == 429:
                raise LLMRateLimitError(retry_after=_retry_delay_seconds(e)) from e
            logger.warning("gemini api error code=%s status=%s message=%s", e.code, e.status, e.message)
            raise LLMProviderError(f"gemini {e.code} {e.status}") from e
        except Exception as e:
            logger.warning("gemini request failed: %s", type(e).__name__)
            raise LLMProviderError(type(e).__name__) from e

        text = response.text
        if not text:
            raise LLMOutputError("empty response")
        try:
            data = schema.model_validate_json(text)
        except ValidationError as e:
            raise LLMOutputError("response does not match schema") from e

        usage = response.usage_metadata
        return LLMResult(
            data=data,
            model=f"{self.provider}/{self._model}",
            total_tokens=usage.total_token_count if usage else None,
        )


def _retry_delay_seconds(error: errors.APIError) -> int | None:
    try:
        details = error.details.get("error", {}).get("details", [])
        for item in details:
            if item.get("@type", "").endswith("RetryInfo"):
                return math.ceil(float(item["retryDelay"].rstrip("s")))
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    return None
