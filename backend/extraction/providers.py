"""Gemini and Groq behind one small interface: take a Document, return JSON text."""

from dataclasses import dataclass
from typing import Protocol

import groq
import httpx
import httpx2
from google import genai
from google.genai import errors, types

from backend.config import Settings
from backend.extraction.documents import Document
from backend.extraction.prompt import SYSTEM_PROMPT, text_prompt
from backend.extraction.schema import InvoiceData

_RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}


class ProviderError(RuntimeError):
    """The model call failed or returned nothing usable."""

    def __init__(self, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.retryable = retryable


@dataclass(frozen=True)
class Completion:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0


class Provider(Protocol):
    name: str
    model: str
    reads_file: bool  # False: it sees only the extracted text, so a person must check

    def extract(self, document: Document) -> Completion: ...


class GeminiProvider:
    """Reads the original PDF or image."""

    name = "gemini"
    reads_file = True

    def __init__(self, settings: Settings, model: str = "") -> None:
        self.model = model or settings.gemini_model
        self._api_key = settings.gemini_api_key.get_secret_value()
        self._max_tokens = settings.llm_max_output_tokens
        self._http = types.HttpOptions(
            timeout=settings.llm_timeout_seconds * 1000,
            retry_options=types.HttpRetryOptions(attempts=1),
        )

    def extract(self, document: Document) -> Completion:
        if not self._api_key:
            raise ProviderError("GEMINI_API_KEY is not set.", retryable=False)
        try:
            with genai.Client(api_key=self._api_key, http_options=self._http) as client:
                response = client.models.generate_content(
                    model=self.model,
                    contents=[
                        types.Part.from_bytes(data=document.data, mime_type=document.mime_type),
                        "Extract the invoice fields from this document.",
                    ],
                    config=types.GenerateContentConfig(
                        system_instruction=SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        response_json_schema=InvoiceData.model_json_schema(),
                        temperature=0,
                        max_output_tokens=self._max_tokens,
                    ),
                )
        except (errors.APIError, httpx.HTTPError, httpx2.HTTPError) as error:
            code = getattr(error, "code", None)
            raise ProviderError(
                f"Gemini call failed: {type(error).__name__} {code or ''}".strip(),
                retryable=code is None or code in _RETRYABLE_STATUS,
            ) from error
        if not response.text:
            raise ProviderError("Gemini returned an empty answer.")
        usage = response.usage_metadata
        return Completion(
            response.text,
            (usage and usage.prompt_token_count) or 0,
            ((usage and usage.candidates_token_count) or 0)
            + ((usage and usage.thoughts_token_count) or 0),
        )


class GroqProvider:
    """Reads the extracted text only."""

    name = "groq"
    reads_file = False

    def __init__(self, settings: Settings) -> None:
        self.model = settings.groq_model
        self._api_key = settings.groq_api_key.get_secret_value()
        self._max_tokens = settings.llm_max_output_tokens
        self._timeout = settings.llm_timeout_seconds

    def extract(self, document: Document) -> Completion:
        if not self._api_key:
            raise ProviderError("GROQ_API_KEY is not set.", retryable=False)
        schema = {"name": "invoice", "strict": True, "schema": InvoiceData.model_json_schema()}
        try:
            with groq.Groq(api_key=self._api_key, timeout=self._timeout, max_retries=0) as client:
                response = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": text_prompt(document.text)},
                    ],
                    response_format={"type": "json_schema", "json_schema": schema},
                    temperature=0,
                    max_completion_tokens=self._max_tokens,
                )
        except groq.APIError as error:
            code = getattr(error, "status_code", None)
            raise ProviderError(
                f"Groq call failed: {type(error).__name__} {code or ''}".strip(),
                retryable=code is None or code in _RETRYABLE_STATUS,
            ) from error
        content = response.choices[0].message.content
        if not content:
            raise ProviderError("Groq returned an empty answer.")
        usage = response.usage
        return Completion(
            content, usage.prompt_tokens if usage else 0, usage.completion_tokens if usage else 0
        )


def build_providers(settings: Settings) -> list[Provider]:
    """The configured provider first, then the other one if it has a key.

    Gemini is two models: the second is asked when the first is busy.
    """
    gemini: list[Provider] = [GeminiProvider(settings)]
    if settings.gemini_backup_model not in ("", settings.gemini_model):
        gemini.append(GeminiProvider(settings, settings.gemini_backup_model))
    text_only: list[Provider] = [GroqProvider(settings)]
    if settings.llm_provider == "groq":
        return text_only + (gemini if settings.gemini_api_key.get_secret_value() else [])
    return gemini + (text_only if settings.groq_api_key.get_secret_value() else [])
