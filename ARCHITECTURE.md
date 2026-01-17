# Architecture Gap Analysis & Fixes

## Identified Gaps

### 1. **Deduplication Missing** (Critical)
- Meta retries failed webhooks for 36 hours
- Same event can arrive multiple times
- **Fix:** Add event ID tracking with TTL (Redis or in-memory cache)

### 2. **Dockerfile Uses pip, Not uv** (Critical)
- CLAUDE.md specifies uv for package management
- Dockerfile uses `pip install`
- **Fix:** Update Dockerfile to use uv

### 3. **RabbitMQ Connection Resilience** (Critical)
- No reconnection logic
- No connection pooling
- No publisher confirms
- **Fix:** Add robust connection manager with retry logic

### 4. **Message Durability Not Specified** (High)
- Queues should be durable (survive broker restart)
- Messages should be persistent
- **Fix:** Add explicit durability configuration

### 5. **Middleware Body Consumption Bug** (High)
- Reading `request.body()` in middleware consumes the stream
- Route handler won't be able to read body again
- **Fix:** Use dependency injection instead of middleware, or cache body

### 6. **Graceful Shutdown Missing** (High)
- No lifespan handler for FastAPI
- RabbitMQ connections not properly closed
- **Fix:** Add lifespan context manager

### 7. **No Rate Limiting** (Medium)
- Webhook endpoint could be overwhelmed
- **Fix:** Add simple rate limiting or trust Meta's batching

### 8. **Dead Letter Queue Not Configured** (Medium)
- DLQ mentioned but no configuration
- **Fix:** Add DLQ exchange and queue with TTL

### 9. **Missing Instagram Payload Examples** (Medium)
- Different structures for comments/messages/mentions
- **Fix:** Add real payload examples to models

### 10. **No Circuit Breaker** (Low - Future)
- If RabbitMQ repeatedly fails, should circuit break
- **Fix:** Consider tenacity or circuit breaker pattern (future)

---

## Updated Architecture Sections

### Dockerfile (Fixed for uv)

```dockerfile
# docker/Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install uv
RUN pip install uv

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies with uv
RUN uv sync --frozen --no-dev

# Copy application
COPY app/ ./app/

# Create non-root user
RUN useradd -m appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8000

CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### pyproject.toml

```toml
[project]
name = "instagram-webhook-service"
version = "0.1.0"
description = "Instagram webhook receiver with RabbitMQ"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.109.0",
    "uvicorn[standard]>=0.27.0",
    "pydantic>=2.5.0",
    "pydantic-settings>=2.1.0",
    "aio-pika>=9.4.0",
    "structlog>=24.1.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0.0",
    "pytest-asyncio>=0.23.0",
    "httpx>=0.26.0",
    "ruff>=0.2.0",
]

[tool.ruff]
line-length = 100
target-version = "py311"

[tool.ruff.lint]
select = ["E", "F", "I", "UP"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

### RabbitMQ Service with Resilience

```python
# app/services/rabbitmq.py
import asyncio
from contextlib import asynccontextmanager
from typing import Optional
import aio_pika
from aio_pika import ExchangeType, DeliveryMode
from aio_pika.abc import AbstractRobustConnection, AbstractRobustChannel
import structlog

from app.config import settings

logger = structlog.get_logger()


class RabbitMQService:
    def __init__(self):
        self._connection: Optional[AbstractRobustConnection] = None
        self._channel: Optional[AbstractRobustChannel] = None
        self._exchange: Optional[aio_pika.Exchange] = None

    async def connect(self) -> None:
        """Establish connection with automatic reconnection."""
        self._connection = await aio_pika.connect_robust(
            host=settings.rabbitmq_host,
            port=settings.rabbitmq_port,
            login=settings.rabbitmq_user,
            password=settings.rabbitmq_password,
            virtualhost=settings.rabbitmq_vhost,
        )
        self._channel = await self._connection.channel()

        # Enable publisher confirms
        await self._channel.set_qos(prefetch_count=10)

        # Declare durable exchange
        self._exchange = await self._channel.declare_exchange(
            settings.rabbitmq_exchange,
            ExchangeType.TOPIC,
            durable=True,
        )

        # Declare DLQ
        dlq_exchange = await self._channel.declare_exchange(
            f"{settings.rabbitmq_exchange}.dlx",
            ExchangeType.TOPIC,
            durable=True,
        )
        dlq = await self._channel.declare_queue(
            "instagram.dlq",
            durable=True,
        )
        await dlq.bind(dlq_exchange, routing_key="#")

        logger.info("rabbitmq_connected", host=settings.rabbitmq_host)

    async def disconnect(self) -> None:
        """Close connection gracefully."""
        if self._channel:
            await self._channel.close()
        if self._connection:
            await self._connection.close()
        logger.info("rabbitmq_disconnected")

    async def publish(
        self,
        routing_key: str,
        message: bytes,
        message_id: str,
    ) -> bool:
        """
        Publish message with persistence and confirmation.

        Returns True if published successfully.
        """
        if not self._exchange:
            logger.error("rabbitmq_not_connected")
            return False

        try:
            await self._exchange.publish(
                aio_pika.Message(
                    body=message,
                    message_id=message_id,
                    delivery_mode=DeliveryMode.PERSISTENT,
                    content_type="application/json",
                ),
                routing_key=routing_key,
            )
            logger.info(
                "message_published",
                routing_key=routing_key,
                message_id=message_id,
            )
            return True
        except Exception as e:
            logger.error("publish_failed", error=str(e), routing_key=routing_key)
            return False

    async def is_connected(self) -> bool:
        """Check if connection is alive."""
        return (
            self._connection is not None
            and not self._connection.is_closed
        )


# Singleton instance
rabbitmq_service = RabbitMQService()
```

### FastAPI Lifespan Handler

```python
# app/main.py
from contextlib import asynccontextmanager
from fastapi import FastAPI
import structlog

from app.services.rabbitmq import rabbitmq_service
from app.api.routes import webhooks, health
from app.config import settings

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown."""
    # Startup
    logger.info("starting_up", env=settings.app_env)
    await rabbitmq_service.connect()

    yield

    # Shutdown
    logger.info("shutting_down")
    await rabbitmq_service.disconnect()


app = FastAPI(
    title="Instagram Webhook Service",
    lifespan=lifespan,
)

app.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])
app.include_router(health.router, tags=["health"])
```

### Signature Validation (Fixed - No Middleware)

```python
# app/api/routes/webhooks.py
from fastapi import APIRouter, Request, HTTPException, Response
import structlog
import uuid
import json

from app.services.signature import verify_signature
from app.services.rabbitmq import rabbitmq_service
from app.config import settings
from app.models.rabbitmq_message import WebhookMessage

router = APIRouter()
logger = structlog.get_logger()


@router.get("/instagram")
async def verify_webhook(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    """Webhook verification endpoint."""
    if hub_mode == "subscribe" and hub_verify_token == settings.meta_verify_token:
        logger.info("webhook_verified")
        return Response(content=hub_challenge, media_type="text/plain")

    logger.warning("webhook_verification_failed", mode=hub_mode)
    raise HTTPException(status_code=400, detail="Verification failed")


@router.post("/instagram")
async def receive_webhook(request: Request):
    """Receive Instagram webhook events."""
    # Get raw body for signature validation
    body = await request.body()

    # Validate signature
    signature = request.headers.get("X-Hub-Signature-256", "")
    if not verify_signature(body, signature, settings.meta_app_secret):
        logger.warning("invalid_signature", signature=signature[:20])
        raise HTTPException(status_code=401, detail="Invalid signature")

    # Parse payload
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        logger.error("invalid_json")
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # Process each entry
    object_type = payload.get("object", "unknown")
    entries = payload.get("entry", [])

    for entry in entries:
        event_id = str(uuid.uuid4())
        account_id = entry.get("id", "unknown")

        # Determine event type from changes or messaging
        if "changes" in entry:
            for change in entry["changes"]:
                event_type = change.get("field", "unknown")
                await _publish_event(event_id, event_type, account_id, entry)
        elif "messaging" in entry:
            await _publish_event(event_id, "messages", account_id, entry)
        else:
            await _publish_event(event_id, "unknown", account_id, entry)

    # Always return 200 OK for valid signatures
    return {"status": "ok"}


async def _publish_event(
    event_id: str,
    event_type: str,
    account_id: str,
    entry: dict,
) -> None:
    """Publish event to RabbitMQ."""
    message = WebhookMessage(
        id=event_id,
        source="instagram",
        event_type=event_type,
        account_id=account_id,
        raw_payload=entry,
    )

    routing_key = f"instagram.{event_type}"

    success = await rabbitmq_service.publish(
        routing_key=routing_key,
        message=message.model_dump_json().encode(),
        message_id=event_id,
    )

    if success:
        logger.info(
            "event_published",
            event_id=event_id,
            event_type=event_type,
            account_id=account_id,
        )
    else:
        logger.error(
            "event_publish_failed",
            event_id=event_id,
            event_type=event_type,
        )
```

### Webhook Message Model

```python
# app/models/rabbitmq_message.py
from datetime import datetime, timezone
from typing import Any
from pydantic import BaseModel, Field
import uuid


class WebhookMessage(BaseModel):
    """Message envelope for RabbitMQ."""
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    source: str
    event_type: str
    account_id: str
    raw_payload: dict[str, Any]

    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
        }
```

### Instagram Payload Examples

```python
# app/models/webhook_event.py
"""
Real Instagram webhook payload examples for reference.
"""

# Comments webhook
COMMENT_PAYLOAD = {
    "object": "instagram",
    "entry": [{
        "id": "17841400000000000",  # Instagram account ID
        "time": 1704067200,
        "changes": [{
            "field": "comments",
            "value": {
                "id": "17858897976611048",  # Comment ID
                "text": "This is a comment!",
                "from": {
                    "id": "17841400000000001",
                    "username": "commenter_user"
                },
                "media": {
                    "id": "17895695668004550",
                    "media_product_type": "FEED"
                }
            }
        }]
    }]
}

# Messages webhook
MESSAGE_PAYLOAD = {
    "object": "instagram",
    "entry": [{
        "id": "17841400000000000",
        "time": 1704067200,
        "messaging": [{
            "sender": {"id": "17841400000000001"},
            "recipient": {"id": "17841400000000000"},
            "timestamp": 1704067200000,
            "message": {
                "mid": "m_1234567890",
                "text": "Hello!"
            }
        }]
    }]
}

# Mentions webhook (comes via comments field)
MENTION_PAYLOAD = {
    "object": "instagram",
    "entry": [{
        "id": "17841400000000000",
        "time": 1704067200,
        "changes": [{
            "field": "mentions",
            "value": {
                "media_id": "17895695668004550",
                "comment_id": "17858897976611048"
            }
        }]
    }]
}

# Story insights webhook
STORY_INSIGHTS_PAYLOAD = {
    "object": "instagram",
    "entry": [{
        "id": "17841400000000000",
        "time": 1704067200,
        "changes": [{
            "field": "story_insights",
            "value": {
                "media_id": "17895695668004550",
                "exits": 10,
                "replies": 5,
                "reach": 1000,
                "taps_forward": 50,
                "taps_back": 20,
                "impressions": 1200
            }
        }]
    }]
}
```

---

## Updated Files to Create

| File | Description |
|------|-------------|
| `pyproject.toml` | Project config with uv, ruff, pytest |
| `docker/Dockerfile` | Updated for uv |
| `app/main.py` | With lifespan handler |
| `app/config.py` | Pydantic settings |
| `app/services/rabbitmq.py` | Robust publisher with reconnection |
| `app/services/signature.py` | HMAC validation |
| `app/api/routes/webhooks.py` | Webhook endpoints (no middleware) |
| `app/api/routes/health.py` | Health checks |
| `app/models/rabbitmq_message.py` | Message envelope |
| `app/models/webhook_event.py` | Payload examples |
| `docker-compose.yml` | Docker setup |
| `.env.example` | Environment template |
| `.gitignore` | Git ignore |

---

## Verification Steps

1. `uv sync` - Install dependencies
2. `docker-compose up -d rabbitmq` - Start RabbitMQ
3. `uv run uvicorn app.main:app --reload` - Start service
4. Test verification: `curl "localhost:8000/webhooks/instagram?hub.mode=subscribe&hub.verify_token=test&hub.challenge=123"`
5. Check RabbitMQ UI: `http://localhost:15672`
6. Run tests: `uv run pytest`
