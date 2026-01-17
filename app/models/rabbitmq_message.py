"""RabbitMQ message models."""

import uuid
from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, Field


class WebhookMessage(BaseModel):
    """Message envelope for RabbitMQ."""

    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str
    event_type: str
    account_id: str
    raw_payload: dict[str, Any]

    def model_dump_json_bytes(self) -> bytes:
        """Serialize to JSON bytes for RabbitMQ."""
        return self.model_dump_json().encode("utf-8")
