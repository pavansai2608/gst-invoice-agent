from pathlib import Path

import pytest

from infra.render_start import environments, postgres_settings

ENV = {
    "PATH": "/bin",
    "DATABASE_URL": "postgresql://demo:p%40ss@db-host/invoices",
    "REVIEW_PASSWORD": "x" * 16,
    "GEMINI_API_KEY": "model-key",
}


def test_ssl_rules_in_the_address_reach_the_database_driver():
    url = "postgresql://demo:secret@ep-x.neon.tech/invoices?sslmode=require&channel_binding=require"
    settings = postgres_settings(url)
    assert settings["PGSSLMODE"] == "require"
    assert settings["PGCHANNELBINDING"] == "require"
    assert settings["POSTGRES_DB"] == "invoices"


def test_database_address_is_split_into_settings():
    assert postgres_settings("postgresql://demo:p%40ss@db-host:6000/invoices") == {
        "POSTGRES_HOST": "db-host",
        "POSTGRES_PORT": "6000",
        "POSTGRES_USER": "demo",
        "POSTGRES_PASSWORD": "p@ss",
        "POSTGRES_DB": "invoices",
    }
    with pytest.raises(SystemExit):
        postgres_settings("")


def test_the_public_web_app_gets_no_database_or_model_secrets():
    backend, screen = environments(ENV)
    assert set(screen) == {
        "PATH",
        "PORT",
        "HOSTNAME",
        "MAX_UPLOAD_MB",
        "NODE_ENV",
        "NEXT_TELEMETRY_DISABLED",
        "BACKEND_URL",
        "API_KEY",
        "REVIEW_PASSWORD",
    }
    assert "GEMINI_API_KEY" not in screen and "POSTGRES_PASSWORD" not in screen
    assert backend["API_KEY"] == screen["API_KEY"] != environments(ENV)[0]["API_KEY"]
    assert "REVIEW_PASSWORD" not in backend


@pytest.mark.parametrize("password", ["", "short"])
def test_it_refuses_to_start_without_a_real_password(password):
    with pytest.raises(SystemExit, match="REVIEW_PASSWORD"):
        environments(ENV | {"REVIEW_PASSWORD": password})


def test_the_render_file_holds_no_secrets():
    text = (Path(__file__).resolve().parents[1] / "render.yaml").read_text()
    for name in ("DATABASE_URL", "GEMINI_API_KEY", "GROQ_API_KEY"):
        assert f"- key: {name}\n        sync: false" in text
    assert '- key: PUBLIC_DEMO\n        value: "true"' in text
    assert "postgresql://" not in text
    assert "\ndatabases:" not in text


def test_a_public_demo_needs_no_password():
    env = {name: value for name, value in ENV.items() if name != "REVIEW_PASSWORD"}
    _, screen = environments(env | {"PUBLIC_DEMO": "true"})
    assert screen["PUBLIC_DEMO"] == "true"
    assert "REVIEW_PASSWORD" not in screen
