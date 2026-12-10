"""Shared Pydantic AI execution helper with transient 429/503 retry handling."""

from __future__ import annotations

import time
from typing import Any, TypeVar

T = TypeVar("T")


def run_agent_sync_with_retry(
    agent: Any,
    prompt: str,
    *,
    agent_name: str,
    max_attempts: int = 4,
    base_delay_sec: float = 2.0,
) -> Any:
    """Run a Pydantic AI agent synchronously with backoff on transient 429/503 errors."""
    last_exc: Exception | None = None
    for attempt in range(1, max_attempts + 1):
        try:
            return agent.run_sync(prompt).output
        except Exception as exc:
            last_exc = exc
            msg = str(exc)
            is_transient = any(
                code in msg
                for code in (
                    "503",
                    "429",
                    "UNAVAILABLE",
                    "RESOURCE_EXHAUSTED",
                    "json_validate_failed",
                    "tool_use_failed",
                )
            )
            if is_transient and attempt < max_attempts:
                time.sleep(base_delay_sec * attempt)
                continue
            break

    raise RuntimeError(
        f"Pydantic AI {agent_name} failed: {type(last_exc).__name__}: {last_exc}"
    ) from last_exc
