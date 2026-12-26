"""Calls to the backend. The review screen never touches the database."""

import os

import httpx


class BackendError(Exception):
    def __init__(self, message: str, issues: list[dict] | None = None) -> None:
        super().__init__(message)
        self.issues = issues or []


def _client() -> httpx.Client:
    url, key = os.environ.get("BACKEND_URL"), os.environ.get("API_KEY")
    if not url or not key:
        raise BackendError("Set BACKEND_URL and API_KEY.")
    return httpx.Client(base_url=url, headers={"X-API-Key": key}, timeout=30)


def _call(method: str, path: str, **kwargs) -> httpx.Response:
    try:
        with _client() as client:
            response = client.request(method, path, **kwargs)
    except httpx.HTTPError as error:
        raise BackendError(f"Cannot reach the backend ({type(error).__name__}).") from error
    if response.is_error:
        try:
            detail = response.json()["detail"]
        except (ValueError, KeyError):
            detail = f"HTTP {response.status_code}"
        if isinstance(detail, dict):
            raise BackendError(detail["message"], detail.get("issues"))
        raise BackendError(str(detail))
    return response


def flagged() -> list[dict]:
    return _call("GET", "/invoices", params={"status": "needs_review", "limit": 200}).json()


def original_file(invoice_id: str) -> bytes:
    return _call("GET", f"/invoices/{invoice_id}/file").content


def approve(invoice_id: str, data: dict, override_reason: str | None) -> None:
    body = {"data": data, "override_reason": override_reason}
    _call("POST", f"/invoices/{invoice_id}/approve", json=body)


def reject(invoice_id: str, reason: str) -> None:
    _call("POST", f"/invoices/{invoice_id}/reject", json={"reason": reason})
