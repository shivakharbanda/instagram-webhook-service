"""RabbitMQ publisher service with connection resilience."""

from typing import Optional

import aio_pika
from aio_pika import DeliveryMode, ExchangeType
from aio_pika.abc import AbstractRobustChannel, AbstractRobustConnection

from app.config import settings
from app.utils.logging import get_logger

logger = get_logger(__name__)

# Event types to create queues for
EVENT_TYPES = [
    "messages",
    "comments",
    "mentions",
    "story_insights",
    "message_reactions",
    "messaging_seen",
    "messaging_postbacks",
]


class RabbitMQService:
    """RabbitMQ publisher with automatic reconnection."""

    def __init__(self) -> None:
        self._connection: Optional[AbstractRobustConnection] = None
        self._channel: Optional[AbstractRobustChannel] = None
        self._exchange: Optional[aio_pika.Exchange] = None

    async def connect(self) -> None:
        """Establish connection with automatic reconnection."""
        logger.info(
            "rabbitmq_connecting",
            host=settings.rabbitmq_host,
            port=settings.rabbitmq_port,
        )

        self._connection = await aio_pika.connect_robust(
            host=settings.rabbitmq_host,
            port=settings.rabbitmq_port,
            login=settings.rabbitmq_user,
            password=settings.rabbitmq_password,
            virtualhost=settings.rabbitmq_vhost,
        )

        self._channel = await self._connection.channel()

        # Declare durable topic exchange
        self._exchange = await self._channel.declare_exchange(
            settings.rabbitmq_exchange,
            ExchangeType.TOPIC,
            durable=True,
        )

        # Declare dead letter exchange and queue
        dlx_exchange = await self._channel.declare_exchange(
            f"{settings.rabbitmq_exchange}.dlx",
            ExchangeType.TOPIC,
            durable=True,
        )

        dlq = await self._channel.declare_queue(
            "instagram.dlq",
            durable=True,
        )
        await dlq.bind(dlx_exchange, routing_key="#")

        # Declare and bind queues for each event type
        for event_type in EVENT_TYPES:
            queue_name = f"instagram.{event_type}"
            routing_key = f"instagram.{event_type}"

            # Declare durable queue with DLX
            queue = await self._channel.declare_queue(
                queue_name,
                durable=True,
                arguments={
                    "x-dead-letter-exchange": f"{settings.rabbitmq_exchange}.dlx",
                    "x-dead-letter-routing-key": event_type,
                },
            )

            # Bind to main exchange
            await queue.bind(self._exchange, routing_key=routing_key)

            logger.info("queue_created", queue=queue_name, routing_key=routing_key)

        # Catch-all queue for unknown event types
        catchall_queue = await self._channel.declare_queue(
            "instagram.unknown",
            durable=True,
            arguments={
                "x-dead-letter-exchange": f"{settings.rabbitmq_exchange}.dlx",
            },
        )
        await catchall_queue.bind(self._exchange, routing_key="instagram.unknown")
        logger.info("queue_created", queue="instagram.unknown", routing_key="instagram.unknown")

        logger.info("rabbitmq_connected", exchange=settings.rabbitmq_exchange)

    async def disconnect(self) -> None:
        """Close connection gracefully."""
        if self._channel and not self._channel.is_closed:
            await self._channel.close()

        if self._connection and not self._connection.is_closed:
            await self._connection.close()

        logger.info("rabbitmq_disconnected")

    async def publish(
        self,
        routing_key: str,
        message: bytes,
        message_id: str,
    ) -> bool:
        """
        Publish message with persistence.

        Args:
            routing_key: Routing key for the message (e.g., instagram.comments)
            message: JSON message body as bytes
            message_id: Unique message ID for deduplication

        Returns:
            True if published successfully, False otherwise
        """
        if not self._exchange:
            logger.error("rabbitmq_not_connected", message_id=message_id)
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
            logger.error(
                "publish_failed",
                error=str(e),
                routing_key=routing_key,
                message_id=message_id,
            )
            return False

    async def is_connected(self) -> bool:
        """Check if connection is alive."""
        return self._connection is not None and not self._connection.is_closed


# Singleton instance
rabbitmq_service = RabbitMQService()
