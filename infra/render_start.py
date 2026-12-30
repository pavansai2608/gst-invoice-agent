"""Run the backend and the web app in one container, for the free demo on Render.

A free Render service cannot receive private traffic, so two services would need a public backend.
Here the backend listens inside the container only, and the web app is all that visitors can reach.
The web app asks for REVIEW_PASSWORD unless PUBLIC_DEMO is true. See docs/RENDER.md.
"""

import os
import secrets
import subprocess
import sys
import time
import urllib.error
import urllib.request
from urllib.parse import parse_qs, unquote, urlsplit

BACKEND = "http://127.0.0.1:8000"
MIN_PASSWORD_LENGTH = 16
START_SECONDS = 600
# Connection rules an address may carry, and the variable the Postgres driver reads each one from.
ADDRESS_OPTIONS = {"sslmode": "PGSSLMODE", "channel_binding": "PGCHANNELBINDING"}


def postgres_settings(url: str) -> dict[str, str]:
    """The host gives one connection address; the backend takes the parts."""
    parts = urlsplit(url)
    if not (parts.hostname and parts.username and parts.password and parts.path.strip("/")):
        raise SystemExit("DATABASE_URL is not a complete Postgres address.")
    query = parse_qs(parts.query)
    # A database reached over the internet (Neon) asks for SSL in its address. Keep that.
    options = {name: query[key][-1] for key, name in ADDRESS_OPTIONS.items() if key in query}
    return options | {
        "POSTGRES_HOST": parts.hostname,
        "POSTGRES_PORT": str(parts.port or 5432),
        "POSTGRES_USER": unquote(parts.username),
        "POSTGRES_PASSWORD": unquote(parts.password),
        "POSTGRES_DB": parts.path.strip("/"),
    }


def environments(env: dict[str, str]) -> tuple[dict[str, str], dict[str, str]]:
    """Settings for the backend, and the few the public web app needs."""
    public = env.get("PUBLIC_DEMO") == "true"
    if not public and len(env.get("REVIEW_PASSWORD", "")) < MIN_PASSWORD_LENGTH:
        raise SystemExit(f"Set REVIEW_PASSWORD to at least {MIN_PASSWORD_LENGTH} characters.")
    # Only these two programs talk to each other, so a new key for every start is enough.
    api_key = secrets.token_urlsafe(32)
    backend = env | postgres_settings(env.get("DATABASE_URL", "")) | {"API_KEY": api_key}
    for name in ("DATABASE_URL", "REVIEW_PASSWORD"):
        backend.pop(name, None)
    screen = {name: env[name] for name in ("PATH", "HOME", "LANG") if name in env}
    screen |= {
        "PORT": env.get("PORT", "10000"),  # set by Render
        "HOSTNAME": "0.0.0.0",  # noqa: S104 - this is the public part
        "MAX_UPLOAD_MB": env.get("MAX_UPLOAD_MB", "10"),
        "NODE_ENV": "production",
        "NEXT_TELEMETRY_DISABLED": "1",
        "BACKEND_URL": BACKEND,
        "API_KEY": api_key,
    }
    if public:
        screen["PUBLIC_DEMO"] = "true"
    else:
        screen["REVIEW_PASSWORD"] = env["REVIEW_PASSWORD"]
    return backend, screen


def wait_until_healthy(backend: subprocess.Popen) -> None:
    deadline = time.monotonic() + START_SECONDS
    while time.monotonic() < deadline and backend.poll() is None:
        try:
            urllib.request.urlopen(f"{BACKEND}/health", timeout=5).close()  # noqa: S310 - fixed URL
            return
        except (urllib.error.URLError, TimeoutError):
            time.sleep(1)
    raise SystemExit("The backend did not start.")


def main() -> int:
    backend_env, screen_env = environments(dict(os.environ))
    subprocess.run(["alembic", "upgrade", "head"], env=backend_env, check=True)  # noqa: S607
    backend = subprocess.Popen(
        ["uvicorn", "backend.api.main:create_app", "--factory", "--port", "8000"],  # noqa: S607
        env=backend_env,
    )
    wait_until_healthy(backend)
    screen = subprocess.Popen(["node", "web/server.js"], env=screen_env)  # noqa: S607
    # If either one stops, stop the container, so that Render starts it again.
    while backend.poll() is None and screen.poll() is None:
        time.sleep(1)
    print("The backend or the web app stopped.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
