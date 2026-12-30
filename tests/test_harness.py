import json
import logging
import threading
from decimal import Decimal

import pytest

from backend.config import get_settings
from backend.extraction import harness
from backend.extraction.documents import Document
from backend.extraction.providers import Completion, ProviderError
from tests.test_invoices import make_label

DOCUMENT = Document(b"%PDF-", "application/pdf", "text")


class Scripted:
    """Returns or raises the next item on each call."""

    reads_file = True

    def __init__(self, name, *script):
        self.name, self.model = name, f"{name}-model"
        self.script, self.calls = list(script), 0

    def extract(self, document):
        self.calls += 1
        step = self.script[min(self.calls, len(self.script)) - 1]
        if isinstance(step, Exception):
            raise step
        return Completion(step, 1000, 200)


GOOD = json.dumps(make_label())
TIMEOUT = ProviderError("timeout")


def run(*providers):
    return harness.run(list(providers), DOCUMENT, "hash", get_settings())


def test_first_provider_is_used_when_it_works():
    first, second = Scripted("gemini", GOOD), Scripted("groq", GOOD)
    assert run(first, second).provider == "gemini"
    assert second.calls == 0


def test_retries_then_succeeds():
    provider = Scripted("gemini", TIMEOUT, "not json", GOOD)
    outcome = run(provider)
    assert provider.calls == 3
    assert [call.ok for call in outcome.calls] == [False, False, True]


def test_non_retryable_error_goes_straight_to_fallback():
    first = Scripted("gemini", ProviderError("no key", retryable=False))
    assert run(first, Scripted("groq", GOOD)).provider == "groq"
    assert first.calls == 1


def test_step_limit_covers_retries_and_fallback():
    models = Scripted("gemini", TIMEOUT), Scripted("backup", TIMEOUT), Scripted("groq", TIMEOUT)
    with pytest.raises(ProviderError, match="Step limit"):
        run(*models)
    assert [model.calls for model in models] == [3, 3, 1]
    assert sum(model.calls for model in models) == get_settings().llm_max_steps


def test_groq_still_gets_a_try_when_both_gemini_models_are_busy():
    busy = ProviderError("Gemini call failed: ServerError 503")
    outcome = run(Scripted("gemini", busy), Scripted("backup", busy), Scripted("groq", GOOD))
    assert outcome.provider == "groq"


def test_each_call_is_logged_with_tokens_and_cost(caplog):
    with caplog.at_level(logging.INFO, logger="backend.extraction.harness"):
        outcome = run(Scripted("gemini", GOOD))
    assert outcome.calls[0].cost_usd == Decimal("0.0008")
    line = next(r.getMessage() for r in caplog.records if "llm_call" in r.getMessage())
    for part in ("ms=", "input_tokens=1000", "output_tokens=200", "cost_usd=0.000800"):
        assert part in line


def test_a_call_past_the_deadline_is_abandoned_and_the_fallback_used():
    release = threading.Event()

    class Hanging(Scripted):
        def extract(self, document):
            release.wait(10)
            return Completion(GOOD)

    settings = get_settings().model_copy(update={"llm_timeout_seconds": 0.05, "llm_max_retries": 0})
    outcome = harness.run([Hanging("gemini"), Scripted("groq", GOOD)], DOCUMENT, "h", settings)
    release.set()
    assert outcome.provider == "groq"
    assert [call.ok for call in outcome.calls] == [False, True]
