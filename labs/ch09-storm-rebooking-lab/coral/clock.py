"""The time the systems believe it is.

In the storm replay every passenger has a simulated clock, set by the
harness before each step, so that holds expire and rate limits apply in
simulated minutes. Outside the replay (adk web, the MCP servers) the clock
runs in real time from the start of the storm.
"""
import contextvars
import time
from datetime import datetime, timedelta

STORM = datetime(2026, 2, 14, 6, 0)
_now: contextvars.ContextVar[datetime | None] = contextvars.ContextVar("coral_now", default=None)
_started = time.time()


def now() -> datetime:
    return _now.get() or STORM + timedelta(seconds=time.time() - _started)


def set_now(t: datetime) -> None:
    _now.set(t)


def advance(seconds: float) -> datetime:
    t = now() + timedelta(seconds=seconds)
    _now.set(t)
    return t
