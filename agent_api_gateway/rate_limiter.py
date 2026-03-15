"""Sliding window rate limiter."""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass
from threading import Lock


@dataclass
class RateLimitConfig:
    """Configuration for a rate limit rule."""

    max_requests: int
    window_seconds: float


class RateLimiter:
    """Thread-safe sliding window rate limiter.

    Tracks per-client request timestamps and enforces configurable
    rate limits using a sliding window algorithm.
    """

    def __init__(
        self,
        max_requests: int = 60,
        window_seconds: float = 60.0,
    ) -> None:
        self._default_config = RateLimitConfig(max_requests, window_seconds)
        self._client_configs: dict[str, RateLimitConfig] = {}
        self._requests: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def _get_config(self, client_id: str) -> RateLimitConfig:
        return self._client_configs.get(client_id, self._default_config)

    def _cleanup(self, client_id: str, window_start: float) -> None:
        """Remove expired timestamps for a client."""
        timestamps = self._requests[client_id]
        self._requests[client_id] = [t for t in timestamps if t > window_start]

    def set_client_limit(
        self, client_id: str, max_requests: int, window_seconds: float
    ) -> None:
        """Override rate limit for a specific client."""
        with self._lock:
            self._client_configs[client_id] = RateLimitConfig(
                max_requests, window_seconds
            )

    def check_limit(self, client_id: str) -> tuple[bool, dict]:
        """Check if a client is within their rate limit.

        Args:
            client_id: Unique identifier for the client.

        Returns:
            Tuple of (allowed, info_dict). info_dict contains
            remaining, limit, reset_at, and retry_after (if blocked).
        """
        now = time.time()
        config = self._get_config(client_id)
        window_start = now - config.window_seconds

        with self._lock:
            self._cleanup(client_id, window_start)
            count = len(self._requests[client_id])

        remaining = max(0, config.max_requests - count)
        allowed = count < config.max_requests

        info = {
            "allowed": allowed,
            "remaining": remaining,
            "limit": config.max_requests,
            "window_seconds": config.window_seconds,
            "reset_at": now + config.window_seconds,
        }

        if not allowed and self._requests[client_id]:
            oldest = min(self._requests[client_id])
            info["retry_after"] = oldest + config.window_seconds - now

        return allowed, info

    def record_request(self, client_id: str) -> None:
        """Record a request timestamp for the client.

        Args:
            client_id: Unique identifier for the client.
        """
        now = time.time()
        with self._lock:
            self._requests[client_id].append(now)

    def get_remaining(self, client_id: str) -> int:
        """Get the number of remaining requests for a client.

        Args:
            client_id: Unique identifier for the client.

        Returns:
            Number of requests remaining in the current window.
        """
        now = time.time()
        config = self._get_config(client_id)
        window_start = now - config.window_seconds

        with self._lock:
            self._cleanup(client_id, window_start)
            count = len(self._requests[client_id])

        return max(0, config.max_requests - count)

    def sliding_window(
        self, client_id: str
    ) -> tuple[bool, int]:
        """Combined check-and-record using sliding window.

        Checks the limit and, if allowed, records the request atomically.

        Args:
            client_id: Unique identifier for the client.

        Returns:
            Tuple of (allowed, remaining_after).
        """
        now = time.time()
        config = self._get_config(client_id)
        window_start = now - config.window_seconds

        with self._lock:
            self._cleanup(client_id, window_start)
            count = len(self._requests[client_id])

            if count >= config.max_requests:
                return False, 0

            self._requests[client_id].append(now)
            remaining = config.max_requests - count - 1

        return True, remaining
