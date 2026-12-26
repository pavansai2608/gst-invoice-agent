"""Gemini and Groq behind one small interface: take a Document, return JSON text."""

from typing import Protocol

import groq
import httpx
from google import genai
from google.genai import errors, types

from backend.config import Settings
from backend.extraction.documents import Document
from backend.extraction.prompt import SYSTEM_PROMPT
from backend.extraction.schema import InvoiceData


class ProviderError(RuntimeError):
    """The model call failed or returned nothing usable."""


class Provider(Protocol):
    name: str
    model: str

    def extract(self, document: Document) -> str: ...


class GeminiProvider:
    """Reads the original PDF or image."""

    name = "gemini"

    def __init__(self, settings: Settings) -> None:
        self.model = settings.gemini_model
        self._api_key = settings.gemini_api_key.get_secret_value()
        self._max_tokens = settings.llm_max_output_tokens
        self._http = types.HttpOptions(
            timeout=settings.llm_timeout_seconds * 1000,
            retry_options=types.HttpRetryOptions(attempts=settings.llm_max_retries + 1),
        )

    def extract(self, document: Document) -> str:
        if not self._api_key:
            raise ProviderError("GEMINI_API_KEY is not set.")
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
        except (errors.APIError, httpx.HTTPError) as error:
            code = getattr(error, "code", "")
            raise ProviderError(f"Gemini call failed: {type(error).__name__} {code}") from error
        if not response.text:
            raise ProviderError("Gemini returned an empty answer.")
        return response.text


class GroqProvider:
    """Reads the extracted text only."""

    name = "groq"

    def __init__(self, settings: Settings) -> None:
        self.model = settings.groq_model
        self._api_key = settings.groq_api_key.get_secret_value()
        self._max_tokens = settings.llm_max_output_tokens
        self._timeout = settings.llm_timeout_seconds
        self._retries = settings.llm_max_retries

    def extract(self, document: Document) -> str:
        if not self._api_key:
            raise ProviderError("GROQ_API_KEY is not set.")
        schema = {"name": "invoice", "strict": True, "schema": InvoiceData.model_json_schema()}
        try:
            with groq.Groq(
                api_key=self._api_key, timeout=self._timeout, max_retries=self._retries
            ) as client:
                response = client.chat.completions.create(
                    model=self.model,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": f"Invoice text:\n<<<\n{document.text}\n>>>"},
                    ],
                    response_format={"type": "json_schema", "json_schema": schema},
                    temperature=0,
                    max_completion_tokens=self._max_tokens,
                )
        except groq.APIError as error:
            code = getattr(error, "status_code", "")
            raise ProviderError(f"Groq call failed: {type(error).__name__} {code}") from error
        content = response.choices[0].message.content
        if not content:
            raise ProviderError("Groq returned an empty answer.")
        return content


def build_providers(settings: Settings) -> list[Provider]:
    """The configured provider first, then the other one if it has a key."""
    primary, fallback = GeminiProvider(settings), GroqProvider(settings)
    fallback_key = settings.groq_api_key
    if settings.llm_provider == "groq":
        primary, fallback = fallback, primary
        fallback_key = settings.gemini_api_key
    return [primary, fallback] if fallback_key.get_secret_value() else [primary]
