"""Optional metrics-only Langfuse spans. Never send case content."""

import logging
import os
from contextlib import contextmanager
from functools import cache


@cache
def _client():
    from langfuse import Langfuse

    return Langfuse()


def _enabled() -> bool:
    return bool(
        os.getenv("IQ_LANGFUSE") == "1"
        and os.getenv("LANGFUSE_PUBLIC_KEY")
        and os.getenv("LANGFUSE_SECRET_KEY")
    )


@contextmanager
def span(name: str, as_type: str = "agent"):
    metadata: dict = {}
    active = None
    observation = None
    if _enabled():
        try:
            candidate = _client().start_as_current_observation(
                name=name, as_type=as_type
            )
            observation = candidate.__enter__()
            active = candidate
        except Exception:  # noqa: BLE001 - optional telemetry must never block reconciliation
            logging.getLogger(__name__).warning("Tracing unavailable")
    try:
        yield metadata
    finally:
        if active and observation is not None:
            try:
                try:
                    observation.update(metadata=metadata)
                finally:
                    active.__exit__(None, None, None)
            except Exception:  # noqa: BLE001 - optional telemetry must never block reconciliation
                logging.getLogger(__name__).warning("Trace export unavailable")


@contextmanager
def child_span(name: str, as_type: str = "tool"):
    """Emit a metrics-only child span for individual MCP tool or planner calls."""
    with span(name, as_type=as_type) as metadata:
        yield metadata
