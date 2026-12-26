"""What the API returns."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from backend.extraction.schema import InvoiceData


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    filename: str
    status: str
    extraction: dict | None
    issues: list | None
    confidence: dict | None
    provider: str | None
    model: str | None
    error: str | None
    created_at: datetime


class ReviewEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    action: str
    changes: dict
    reason: str | None
    created_at: datetime


class InvoiceDetail(InvoiceOut):
    history: list[ReviewEventOut]


class ApproveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Raw values as typed; validated as InvoiceData after checking nothing is unreadable.
    data: dict
    override_reason: str | None = Field(default=None, min_length=3, max_length=500)


class RejectIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=3, max_length=500)


__all__ = ["ApproveIn", "InvoiceData", "InvoiceDetail", "InvoiceOut", "RejectIn"]
