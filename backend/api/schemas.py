"""What the API returns."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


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
