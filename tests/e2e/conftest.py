"""E2E tests run against the started stack (Compose) with the real model."""

import os
import random
from pathlib import Path

import httpx
import pytest

from backend.config import Settings

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def test_env():
    """Replaces the unit-test fixture of the same name: E2E uses the real settings."""


@pytest.fixture(scope="session")
def stack():
    settings = Settings(_env_file=ROOT / ".env")
    if not settings.gemini_api_key.get_secret_value():
        pytest.skip("SKIPPED: GEMINI_API_KEY is not set, so the real-model E2E tests did not run.")
    env = dict(
        line.split("=", 1)
        for line in (ROOT / ".env").read_text().splitlines()
        if "=" in line and not line.startswith("#")
    )
    return {
        "settings": settings,
        "api": f"http://127.0.0.1:{env['BACKEND_PORT']}",
        "review": f"http://127.0.0.1:{env['REVIEW_PORT']}",
        # Compose takes a value from the shell before the one in .env.
        "password": os.environ.get("REVIEW_PASSWORD", env.get("REVIEW_PASSWORD", "")),
    }


@pytest.fixture
def api(stack):
    key = stack["settings"].api_key.get_secret_value()
    with httpx.Client(base_url=stack["api"], headers={"X-API-Key": key}, timeout=200) as client:
        yield client


@pytest.fixture
def seed():
    """A new invoice each run, so nothing is answered from the cache or flagged as a duplicate."""
    return random.SystemRandom().randrange(10_000, 10_000_000)
