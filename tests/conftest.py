import pytest

from backend.config import Settings, get_settings

# Port 1 has nothing listening, so database calls fail quickly.
TEST_ENV = {
    "POSTGRES_HOST": "127.0.0.1",
    "POSTGRES_PORT": "1",
    "POSTGRES_USER": "test",
    "POSTGRES_PASSWORD": "test",
    "POSTGRES_DB": "test",
    "CORS_ORIGINS": "http://allowed.test",
    "API_KEY": "test-api-key-0123456789",
    "GEMINI_API_KEY": "",
    "GROQ_API_KEY": "",
    "LLM_RETRY_DELAY_SECONDS": "0",
    "COMPANY_GSTIN": "36AAACS1234K1ZI",
}


@pytest.fixture(autouse=True)
def test_env(monkeypatch, tmp_path):
    """Give every test known settings and keep the real .env out of reach."""
    monkeypatch.chdir(tmp_path)
    # Also drop settings exported into the shell, for example by `source .env`.
    for name in Settings.model_fields:
        monkeypatch.delenv(name.upper(), raising=False)
    for name, value in TEST_ENV.items():
        monkeypatch.setenv(name, value)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()
