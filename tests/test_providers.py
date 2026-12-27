import httpx
import httpx2
import pytest

from backend.config import get_settings
from backend.extraction import providers
from backend.extraction.documents import Document


@pytest.mark.parametrize("error", [httpx.ReadTimeout("slow"), httpx2.ReadTimeout("slow")])
def test_gemini_network_errors_are_retryable_provider_errors(monkeypatch, error):
    def fail(**kwargs):
        raise error

    monkeypatch.setenv("GEMINI_API_KEY", "not-a-real-key")
    get_settings.cache_clear()
    monkeypatch.setattr(providers.genai, "Client", fail)
    with pytest.raises(providers.ProviderError) as raised:
        providers.GeminiProvider(get_settings()).extract(Document(b"%PDF-", "application/pdf", ""))
    assert raised.value.retryable
