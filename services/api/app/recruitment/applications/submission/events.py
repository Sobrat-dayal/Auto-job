"""Non-blocking EventBus publisher helper for Stage 34 Submission Engine."""

from __future__ import annotations

from typing import Any

from app.schemas.events import EventEnvelope


async def publish_submission_event(event_type: str, payload: dict[str, Any]) -> None:
    """Publishes a Stage 34 event onto the global EventBus when initialized."""
    try:
        from app.services.service_container import service_container

        if getattr(service_container, "event_bus", None):
            await service_container.event_bus.publish(
                EventEnvelope(
                    event_type=event_type,
                    source="stage34_application_submission",
                    payload=payload,
                )
            )
    except Exception:
        pass
