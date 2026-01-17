"""Health check endpoints."""

from fastapi import APIRouter, HTTPException

from app.services.rabbitmq import rabbitmq_service

router = APIRouter()


@router.get("/health")
async def health() -> dict:
    """Liveness probe - always returns healthy if service is running."""
    return {"status": "healthy"}


@router.get("/ready")
async def ready() -> dict:
    """Readiness probe - checks if RabbitMQ is connected."""
    if await rabbitmq_service.is_connected():
        return {"status": "ready", "rabbitmq": "connected"}

    raise HTTPException(status_code=503, detail="RabbitMQ not connected")
