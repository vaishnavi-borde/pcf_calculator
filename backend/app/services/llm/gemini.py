import json
import logging
from google import genai
from google.genai.errors import APIError
from pydantic import BaseModel, ValidationError
from typing import Type, TypeVar, get_origin, get_args
from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

class GeminiServiceError(Exception):
    """Raised when the Gemini LLM service fails or is unavailable."""
    def __init__(self, message: str, status_code: int = 500):
        super().__init__(message)
        self.status_code = status_code

class GeminiQuotaExceededError(GeminiServiceError):
    """Raised when Gemini rate limits or daily quota limits are exceeded (HTTP 429)."""
    def __init__(self, message: str):
        super().__init__(message, status_code=429)

class GeminiAuthenticationError(GeminiServiceError):
    """Raised when Gemini API key is missing or invalid (HTTP 401/403)."""
    def __init__(self, message: str):
        super().__init__(message, status_code=401)

class GeminiAdapter:
    def __init__(self):
        self.api_key = settings.GOOGLE_API_KEY
        self.model = settings.GEMINI_MODEL
        if self.api_key:
            self.client = genai.Client(api_key=self.api_key, http_options={"timeout": 60000})
        else:
            self.client = None

    def _is_mocked(self) -> bool:
        return not self.api_key

    def _get_models_to_try(self) -> list[str]:
        models = [self.model]
        fallbacks = getattr(settings, "GEMINI_FALLBACK_MODELS", ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite"])
        for m in fallbacks:
            if m not in models:
                models.append(m)
        return models

    def generate_content(self, prompt: str) -> str:
        if self._is_mocked():
            if getattr(settings, "ALLOW_MOCK_LLM", False):
                return "MOCKED_RESPONSE"
            raise GeminiServiceError("Gemini API key is not configured and mock responses are disabled.")
        
        last_error = None
        for current_model in self._get_models_to_try():
            try:
                response = self.client.models.generate_content(
                    model=current_model,
                    contents=prompt,
                )
                return response.text
            except Exception as e:
                last_error = e
                if isinstance(e, APIError) and e.code == 429:
                    raise GeminiQuotaExceededError(f"Gemini API quota exceeded (429): {e.message}") from e
                logger.warning(f"Gemini error with model {current_model}: {e}. Trying fallback if available.")
        
        if isinstance(last_error, APIError) and last_error.code == 429:
            raise GeminiQuotaExceededError(f"Gemini API quota exceeded (429): {last_error.message}") from last_error
        raise GeminiServiceError(f"Gemini generation error: {str(last_error)}") from last_error

    def generate_structured(self, prompt: str, schema: Type[T]) -> T:
        if self._is_mocked():
            if getattr(settings, "ALLOW_MOCK_LLM", False):
                fields = {}
                for field_name, field_info in schema.model_fields.items():
                    if field_info.annotation == str:
                        fields[field_name] = "Mocked String"
                    elif field_info.annotation == bool:
                        fields[field_name] = True
                    elif field_info.annotation == list or getattr(field_info.annotation, '__origin__', None) == list:
                        fields[field_name] = ["Mocked List Item"]
                    else:
                        fields[field_name] = None
                return schema(**fields)
            raise GeminiServiceError("Gemini API key is not configured and mock responses are disabled.")
            
        last_error = None
        models_to_try = self._get_models_to_try()
        for idx, current_model in enumerate(models_to_try):
            try:
                response = self.client.models.generate_content(
                    model=current_model,
                    contents=prompt,
                    config=genai.types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema,
                    ),
                )
                return schema.model_validate_json(response.text)
            except Exception as e:
                last_error = e
                if isinstance(e, GeminiServiceError):
                    raise e
                if isinstance(e, APIError):
                    if e.code == 429:
                        logger.error(f"Gemini API Quota/Rate Limit Exceeded (429): {e.message}")
                        raise GeminiQuotaExceededError(f"Gemini API quota exceeded (429): {e.message}") from e
                    elif e.code in [401, 403]:
                        logger.error(f"Gemini API Authentication/Authorization Error ({e.code}): Check API key configuration.")
                        raise GeminiAuthenticationError(f"Gemini API authentication failed ({e.code}): {e.message}") from e
                    elif e.code in [503, 504, 404] and idx < len(models_to_try) - 1:
                        logger.warning(f"Gemini model {current_model} returned {e.code} ({e.message}). Attempting fallback to {models_to_try[idx+1]}...")
                        continue
                elif isinstance(e, ValidationError):
                    break
                elif idx < len(models_to_try) - 1:
                    logger.warning(f"Unexpected error with model {current_model}: {e}. Attempting fallback...")
                    continue
        
        if isinstance(last_error, APIError):
            if last_error.code == 429:
                logger.error(f"Gemini API Quota/Rate Limit Exceeded (429): {last_error.message}")
                raise GeminiQuotaExceededError(f"Gemini API quota exceeded (429): {last_error.message}") from last_error
            elif last_error.code in [401, 403]:
                logger.error(f"Gemini API Authentication/Authorization Error ({last_error.code}): Check API key configuration.")
                raise GeminiAuthenticationError(f"Gemini API authentication failed ({last_error.code}): {last_error.message}") from last_error
            elif last_error.code == 503:
                logger.error(f"Gemini API Service Unavailable (503): {last_error.message}")
                raise GeminiServiceError(f"Gemini API service temporarily unavailable (503): {last_error.message}", status_code=503) from last_error
            elif last_error.code == 504:
                logger.error(f"Gemini API Deadline Exceeded (504): {last_error.message}")
                raise GeminiServiceError(f"Gemini API deadline expired (504): {last_error.message}", status_code=504) from last_error
            else:
                logger.error(f"Gemini API Error ({last_error.code}): {last_error.message}")
                raise GeminiServiceError(f"Gemini API error ({last_error.code}): {last_error.message}", status_code=last_error.code) from last_error
        elif isinstance(last_error, ValidationError):
            logger.error(f"Structured Output Validation Error: {last_error}")
            raise GeminiServiceError(f"Failed to validate model structured response: {last_error}") from last_error
        else:
            logger.error(f"Unexpected Network or Parsing Error: {type(last_error).__name__} - {str(last_error)}")
            raise GeminiServiceError(f"Gemini service error: {str(last_error)}") from last_error
