"""FastAPI application entry point."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.routes import health, webhooks
from app.config import settings
from app.services.rabbitmq import rabbitmq_service
from app.utils.logging import get_logger, setup_logging

# Setup logging
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle application startup and shutdown."""
    # Startup
    logger.info("starting_up", env=settings.app_env, port=settings.app_port)

    try:
        await rabbitmq_service.connect()
    except Exception as e:
        logger.error("rabbitmq_connection_failed", error=str(e))
        # Don't fail startup - service can still receive webhooks
        # They just won't be published until RabbitMQ is available

    yield

    # Shutdown
    logger.info("shutting_down")
    await rabbitmq_service.disconnect()


app = FastAPI(
    title="Instagram Webhook Service",
    description="Receives Instagram webhook events and publishes them to RabbitMQ",
    version="0.1.0",
    lifespan=lifespan,
)

# Include routers
app.include_router(webhooks.router, prefix="/webhooks", tags=["webhooks"])
app.include_router(health.router, tags=["health"])


@app.get("/")
async def root() -> dict:
    """Root endpoint."""
    return {
        "service": "instagram-webhook-service",
        "version": "0.1.0",
        "status": "running",
    }
