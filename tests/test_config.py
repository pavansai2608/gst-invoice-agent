import os
import subprocess
from pathlib import Path

import pytest

from backend.config import ConfigError, get_settings


def test_missing_setting_is_named(monkeypatch):
    monkeypatch.delenv("POSTGRES_PASSWORD")
    with pytest.raises(ConfigError, match="POSTGRES_PASSWORD"):
        get_settings()


def test_wildcard_cors_is_rejected(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(ConfigError, match="CORS_ORIGINS"):
        get_settings()


def test_error_does_not_leak_values(monkeypatch):
    monkeypatch.setenv("POSTGRES_PORT", "not-a-port-secret")
    with pytest.raises(ConfigError) as error:
        get_settings()
    assert "not-a-port-secret" not in str(error.value)


def test_password_hidden_in_database_url(monkeypatch):
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/word")
    assert "p@ss/word" not in str(get_settings().database_url)


def test_env_example_can_be_sourced():
    """The README says `source .env`, so a value with spaces has to be quoted."""
    example = Path(__file__).parents[1] / ".env.example"
    script = 'set -a; source "$1"; printf %s "$TALLY_CGST_LEDGER"'
    result = subprocess.run(  # noqa: S603 - fixed script, repo file
        ["bash", "-c", script, "bash", str(example)],  # noqa: S607
        capture_output=True,
        text=True,
        env={"PATH": os.environ["PATH"]},
        timeout=10,
    )
    assert (result.returncode, result.stderr, result.stdout) == (0, "", "Input CGST")
