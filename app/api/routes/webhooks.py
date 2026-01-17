"""Instagram webhook endpoints."""

import json
import uuid

from fastapi import APIRouter, HTTPException, Query, Request, Response

from app.config import settings
from app.models.rabbitmq_message import WebhookMessage
from app.services.rabbitmq import rabbitmq_service
from app.services.signature import verify_signature
from app.utils.logging import get_logger

router = APIRouter()
logger = get_logger(__name__)


@router.get("/instagram")
async def verify_webhook(
    hub_mode: str | None = Query(None, alias="hub.mode"),
    hub_verify_token: str | None = Query(None, alias="hub.verify_token"),
    hub_challenge: str | None = Query(None, alias="hub.challenge"),
) -> Response:
    """
    Webhook verification endpoint.

    Meta sends a GET request with hub.mode, hub.verify_token, and hub.challenge
    to verify ownership of the webhook URL.
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.meta_verify_token:
        logger.info("webhook_verified")
        return Response(content=hub_challenge or "", media_type="text/plain")

    logger.warning(
        "webhook_verification_failed",
        mode=hub_mode,
        token_match=hub_verify_token == settings.meta_verify_token,
    )
    raise HTTPException(status_code=400, detail="Verification failed")


@router.post("/instagram")
async def receive_webhook(request: Request) -> dict:
    """
    Receive Instagram webhook events.

    Validates X-Hub-Signature-256, parses the payload, and publishes
    each event to RabbitMQ.
    """
    # Get raw body for signature validation
    body = await request.body()

    # Validate signature
    signature = request.headers.get("X-Hub-Signature-256", "")

    if not verify_signature(body, signature, settings.meta_app_secret):
        logger.warning("invalid_signature", signature_prefix=signature[:20] if signature else "")
        raise HTTPException(status_code=401, detail="Invalid signature")

    # Parse payload
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as e:
        logger.error("invalid_json", error=str(e))
        raise HTTPException(status_code=400, detail="Invalid JSON")

    # Process entries
    object_type = payload.get("object", "unknown")
    entries = payload.get("entry", [])

    logger.info(
        "webhook_received",
        object_type=object_type,
        entry_count=len(entries),
    )

    for entry in entries:
        account_id = entry.get("id", "unknown")

        # Handle "changes" array (comments, mentions, story_insights, etc.)
        if "changes" in entry:
            for change in entry["changes"]:
                event_type = change.get("field", "unknown")
                await _publish_event(
                    event_type=event_type,
                    account_id=account_id,
                    entry=entry,
                )

        # Handle "messaging" array (DMs)
        elif "messaging" in entry:
            await _publish_event(
                event_type="messages",
                account_id=account_id,
                entry=entry,
            )

        # Unknown structure - publish anyway
        else:
            await _publish_event(
                event_type="unknown",
                account_id=account_id,
                entry=entry,
            )

    # Always return 200 OK for valid webhooks
    return {"status": "ok"}


async def _publish_event(event_type: str, account_id: str, entry: dict) -> None:
    """Publish a single event to RabbitMQ."""
    event_id = str(uuid.uuid4())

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
        message=message.model_dump_json_bytes(),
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
            account_id=account_id,
        )
