# Instagram Webhook Service

## Project Overview
A Python FastAPI service that receives Instagram webhook events from Meta and publishes them to RabbitMQ for downstream processing.

## Package Management
**We use `uv` for package management** - NOT pip directly.

```bash
# Install dependencies
uv sync

# Add a new dependency
uv add <package>

# Add dev dependency
uv add --dev <package>

# Run with uv
uv run uvicorn app.main:app --reload
```

## Tech Stack
- **Runtime:** Python 3.11+
- **Framework:** FastAPI
- **Server:** Uvicorn
- **Message Queue:** RabbitMQ
- **AMQP Client:** aio-pika
- **Validation:** Pydantic v2

## Project Structure
```
app/
├── main.py              # FastAPI entry point
├── config.py            # Settings (pydantic-settings)
├── dependencies.py      # DI (RabbitMQ connection)
├── api/
│   ├── routes/
│   │   ├── webhooks.py  # GET/POST /webhooks/instagram
│   │   └── health.py    # Health check endpoints
│   └── middleware/
│       └── signature.py # X-Hub-Signature-256 validation
├── models/
│   ├── webhook_event.py # Instagram payload models
│   └── rabbitmq_message.py
├── services/
│   ├── rabbitmq.py      # Publisher service
│   └── signature.py     # HMAC-SHA256 verification
└── utils/
    └── logging.py       # Structured logging
```

## Commands

### Development
```bash
# Start all services
docker-compose up -d

# Run locally (outside Docker)
uv run uvicorn app.main:app --reload --port 8000

# Run tests
uv run pytest

# Format code
uv run ruff format .

# Lint
uv run ruff check .
```

### Docker
```bash
docker-compose up -d          # Start services
docker-compose down           # Stop services
docker-compose logs -f        # View logs
```

## Environment Variables
Required in `.env`:
- `META_APP_SECRET` - From Meta App Dashboard > Settings > Basic
- `META_VERIFY_TOKEN` - Your custom verification token

## Key Patterns

### Webhook Signature Validation
All POST requests to `/webhooks/*` must include valid `X-Hub-Signature-256` header.

### RabbitMQ Publishing
Events are published to `instagram.events` exchange with routing keys:
- `instagram.comments`
- `instagram.messages`
- `instagram.mentions`
- etc.

### Error Handling
- Return 200 OK for all valid webhooks (even if downstream fails)
- Meta retries failed webhooks for 36 hours
