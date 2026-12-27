"""The one place that decides how a model is called.

Provider choice and order, retries, the total step limit, timeouts, the answer cache and per-call
logging all live here.
There is no free-running agent: the steps are fixed and every call is counted.
"""

import logging
import threading
import time
from dataclasses import dataclass
from decimal import Decimal

from pydantic import ValidationError
from sqlalchemy.orm import Session

from backend.config import Settings
from backend.db.models import LlmCache
from backend.extraction.documents import Document
from backend.extraction.prompt import PROMPT_VERSION
from backend.extraction.providers import Completion, Provider, ProviderError
from backend.extraction.schema import InvoiceData

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Call:
    provider: str
    model: str
    ok: bool
    seconds: float
    input_tokens: int
    output_tokens: int
    cost_usd: Decimal


@dataclass(frozen=True)
class Outcome:
    data: InvoiceData
    provider: str
    model: str
    calls: list[Call]
    reads_file: bool


def cost_usd(settings: Settings, provider: str, completion: Completion) -> Decimal:
    """Estimate at published paid prices (per million tokens), even on a free tier."""
    if provider == "gemini":
        prices = settings.gemini_input_price, settings.gemini_output_price
    elif provider == "groq":
        prices = settings.groq_input_price, settings.groq_output_price
    else:
        return Decimal(0)
    spent = completion.input_tokens * prices[0] + completion.output_tokens * prices[1]
    return spent / Decimal(1_000_000)


def _extract_in_time(provider: Provider, document: Document, seconds: float) -> Completion:
    """A hard deadline for the whole call. Client timeouts only limit each wait for data, so a
    server that answers slowly can run far past them."""
    result: list = []

    def work() -> None:
        try:
            result.append(provider.extract(document))
        except BaseException as error:  # noqa: BLE001 - handed to the caller below
            result.append(error)

    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    if not result:
        raise ProviderError(f"{provider.name} did not answer within {seconds:g} seconds.")
    if isinstance(result[0], BaseException):
        raise result[0]
    return result[0]


def _call(provider: Provider, document: Document, settings: Settings, calls: list[Call]):
    started = time.monotonic()
    completion, data, failure = Completion(""), None, None
    try:
        completion = _extract_in_time(provider, document, settings.llm_timeout_seconds)
        data = InvoiceData.model_validate_json(completion.text)
    except ProviderError as error:
        failure = error
    except ValidationError:
        failure = ProviderError(f"{provider.name} returned data that does not fit.")
    call = Call(
        provider=provider.name,
        model=provider.model,
        ok=failure is None,
        seconds=time.monotonic() - started,
        input_tokens=completion.input_tokens,
        output_tokens=completion.output_tokens,
        cost_usd=cost_usd(settings, provider.name, completion),
    )
    calls.append(call)
    logger.info(
        "llm_call provider=%s model=%s ok=%s ms=%d input_tokens=%d output_tokens=%d cost_usd=%.6f",
        call.provider, call.model, call.ok, call.seconds * 1000,
        call.input_tokens, call.output_tokens, call.cost_usd,
    )  # fmt: skip
    if failure:
        raise failure
    return data, completion.text


def run(
    providers: list[Provider],
    document: Document,
    file_hash: str,
    settings: Settings,
    session: Session | None = None,
) -> Outcome:
    """Try each provider in order until one gives a valid answer or the step limit is reached."""
    calls: list[Call] = []
    errors: list[str] = []
    for provider in providers:
        key = (file_hash, provider.model, PROMPT_VERSION)
        cached = session.get(LlmCache, key) if session else None
        if cached:
            data = InvoiceData.model_validate_json(cached.response)
            return Outcome(data, provider.name, provider.model, calls, provider.reads_file)
        for attempt in range(settings.llm_max_retries + 1):
            if len(calls) >= settings.llm_max_steps:
                errors.append("Step limit reached.")
                raise ProviderError(" ".join(errors), retryable=False)
            if attempt:
                time.sleep(settings.llm_retry_delay_seconds * attempt)
            try:
                data, raw = _call(provider, document, settings, calls)
            except ProviderError as error:
                logger.warning("Extraction with %s failed: %s", provider.name, error)
                errors.append(str(error))
                if not error.retryable:
                    break
                continue
            if session:
                session.merge(
                    LlmCache(
                        file_hash=file_hash,
                        model=provider.model,
                        prompt_version=PROMPT_VERSION,
                        response=raw,
                    )
                )
            return Outcome(data, provider.name, provider.model, calls, provider.reads_file)
    raise ProviderError(" ".join(errors) or "No provider is configured.", retryable=False)
