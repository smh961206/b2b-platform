import json
from dataclasses import dataclass
from typing import Protocol

import pika

from app.core.config import get_settings


class EventTransport(Protocol):
    def publish(self, envelope: dict[str, object]) -> None: ...


@dataclass
class RabbitMQTransport:
    exchange: str = "b2b.domain"

    def publish(self, envelope: dict[str, object]) -> None:
        settings = get_settings()
        parameters = pika.URLParameters(settings.rabbitmq_url)
        connection = pika.BlockingConnection(parameters)
        try:
            channel = connection.channel()
            channel.exchange_declare(exchange=self.exchange, exchange_type="topic", durable=True)
            channel.basic_publish(
                exchange=self.exchange,
                routing_key=str(envelope["event_type"]),
                body=json.dumps(envelope, ensure_ascii=False, default=str).encode("utf-8"),
                properties=pika.BasicProperties(
                    delivery_mode=2,
                    content_type="application/json",
                    message_id=str(envelope["event_id"]),
                ),
                mandatory=True,
            )
        finally:
            connection.close()


@dataclass
class InProcessTransport:
    """Development transport; delivery idempotency is still enforced by Inbox."""

    delivered: list[dict[str, object]]

    def publish(self, envelope: dict[str, object]) -> None:
        self.delivered.append(envelope)
