"""
Shared request-level Gemini rate limiter & HTTP 429 retry policy.

Guarantees:
  - Enforces a process-wide RPM cap (with safety margin below Free Tier 15 RPM)
    across EVERY Gemini generation call — including multi-step tool-calling rounds,
    streaming calls, non-streaming fallbacks, and final synthesis calls.
  - Parses Retry-After / Gemini RetryInfo / "Please retry in Xs" hints.
  - Never retries non-retryable auth, permission, invalid-request, or daily-quota errors.
  - Logs retry attempts and actual wait durations without ever logging API keys.
"""
import collections
import logging
import re
import threading
import time
from typing import Optional

from app.config import get_settings

logger = logging.getLogger(__name__)

_RATE_LOCK = threading.Lock()
_CALL_TIMESTAMPS: collections.deque[float] = collections.deque()

_NON_RETRYABLE_TOKENS = (
    "400 ",
    "401 ",
    "403 ",
    "404 ",
    "unauthenticated",
    "permission_denied",
    "invalid_argument",
    "api_key_invalid",
    "api key not valid",
    "not_found",
)

_DAILY_QUOTA_TOKENS = (
    "perday",
    "per day",
    "requestsperday",
    "daily quota",
)

_RETRY_IN_RE = re.compile(r"retry\s+in\s+([0-9]+(?:\.[0-9]+)?)\s*s", re.I)
_RETRY_DELAY_RE = re.compile(r"['\"]?retryDelay['\"]?\s*[:=]\s*['\"]?([0-9]+(?:\.[0-9]+)?)s?['\"]?", re.I)


def reset_gemini_rate_limiter_for_tests() -> None:
    """Clear shared call timestamps (used only by unit tests)."""
    with _RATE_LOCK:
        _CALL_TIMESTAMPS.clear()


def acquire_gemini_slot(rpm_limit: Optional[int] = None) -> float:
    """
    Block until a Gemini API request slot is available under the configured RPM limit.
    Enforces both minimum spacing (60 / rpm) and a strict 60s sliding-window cap.
    Returns seconds waited.
    """
    settings = get_settings()
    rpm = int(rpm_limit if rpm_limit is not None else settings.gemini_rpm_limit)
    if rpm <= 0:
        return 0.0

    min_interval = 60.0 / float(rpm)
    total_waited = 0.0

    while True:
        with _RATE_LOCK:
            now = time.monotonic()
            cutoff = now - 60.0
            while _CALL_TIMESTAMPS and _CALL_TIMESTAMPS[0] <= cutoff:
                _CALL_TIMESTAMPS.popleft()

            wait_s = 0.0
            if len(_CALL_TIMESTAMPS) >= rpm:
                wait_s = max(wait_s, (_CALL_TIMESTAMPS[0] + 60.0) - now + 0.05)
            if _CALL_TIMESTAMPS:
                since_last = now - _CALL_TIMESTAMPS[-1]
                if since_last < min_interval:
                    wait_s = max(wait_s, min_interval - since_last)

            if wait_s <= 0.0:
                _CALL_TIMESTAMPS.append(now)
                return round(total_waited, 3)

        time.sleep(wait_s)
        total_waited += wait_s


def _error_status_code(exc: BaseException) -> Optional[int]:
    for attr in ("code", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
    resp = getattr(exc, "response", None)
    if resp is not None:
        sc = getattr(resp, "status_code", None)
        if isinstance(sc, int):
            return sc
    return None


def is_daily_quota_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return any(tok in msg for tok in _DAILY_QUOTA_TOKENS)


def is_rate_limit_error(exc: BaseException) -> bool:
    if _error_status_code(exc) == 429:
        return True
    msg = str(exc).lower()
    return "429" in msg or "resource_exhausted" in msg or "rate limit" in msg or "quota exceeded" in msg


def is_non_retryable_error(exc: BaseException) -> bool:
    if is_daily_quota_error(exc):
        return True
    code = _error_status_code(exc)
    if code in (400, 401, 403, 404):
        return True
    msg = str(exc).lower()
    return any(tok in msg for tok in _NON_RETRYABLE_TOKENS)


def extract_retry_delay_seconds(exc: BaseException) -> Optional[float]:
    """Extract Retry-After header, Gemini RetryInfo retryDelay, or 'Please retry in Xs' hint."""
    # Check HTTP response Retry-After header if attached
    resp = getattr(exc, "response", None)
    if resp is not None:
        headers = getattr(resp, "headers", None)
        if headers:
            ra = headers.get("retry-after") or headers.get("Retry-After")
            if ra:
                try:
                    return max(1.0, float(ra))
                except (TypeError, ValueError):
                    pass

    text = str(exc)
    m = _RETRY_IN_RE.search(text)
    if m:
        return max(1.0, float(m.group(1)))
    m2 = _RETRY_DELAY_RE.search(text)
    if m2:
        return max(1.0, float(m2.group(1)))
    return None


def compute_backoff_seconds(exc: BaseException, attempt: int, base_seconds: Optional[float] = None) -> float:
    """Use provider retry hint (+ small buffer) when available; otherwise capped exponential backoff."""
    settings = get_settings()
    base = float(base_seconds if base_seconds is not None else settings.gemini_retry_base_seconds)
    hinted = extract_retry_delay_seconds(exc)
    if hinted is not None:
        return round(min(75.0, hinted + 1.0), 2)
    return round(min(75.0, base * (2 ** attempt)), 2)
