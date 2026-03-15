"""Usage analytics for the API gateway."""

from __future__ import annotations

import time
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from threading import Lock
from typing import Optional


@dataclass
class RequestRecord:
    """Minimal record for analytics."""

    timestamp: float
    agent_id: str
    model: str
    path: str
    status: int
    latency_ms: float
    metadata: dict = field(default_factory=dict)


class UsageAnalytics:
    """Collects and computes usage analytics for the gateway.

    Provides real-time metrics including request rates, top consumers,
    error rates, and latency percentiles.
    """

    def __init__(self) -> None:
        self._records: list[RequestRecord] = []
        self._lock = Lock()

    def record(
        self,
        agent_id: str,
        model: str,
        path: str,
        status: int,
        latency_ms: float,
        metadata: Optional[dict] = None,
    ) -> None:
        """Record a request for analytics.

        Args:
            agent_id: The agent that made the request.
            model: The model used.
            path: Request path.
            status: HTTP status code.
            latency_ms: Response latency in milliseconds.
            metadata: Additional metadata.
        """
        record = RequestRecord(
            timestamp=time.time(),
            agent_id=agent_id,
            model=model,
            path=path,
            status=status,
            latency_ms=latency_ms,
            metadata=metadata or {},
        )
        with self._lock:
            self._records.append(record)

    def _filter(
        self, since: Optional[float] = None
    ) -> list[RequestRecord]:
        cutoff = since or 0.0
        with self._lock:
            return [r for r in self._records if r.timestamp >= cutoff]

    def requests_per_hour(self, hours: int = 24) -> list[dict]:
        """Get request counts bucketed by hour.

        Args:
            hours: Number of past hours to include.

        Returns:
            List of dicts with 'hour' and 'count' keys.
        """
        now = time.time()
        since = now - (hours * 3600)
        records = self._filter(since)

        buckets: dict[int, int] = defaultdict(int)
        for r in records:
            hour_bucket = int((r.timestamp - since) // 3600)
            buckets[hour_bucket] += 1

        return [
            {"hour": h, "count": buckets.get(h, 0)}
            for h in range(hours)
        ]

    def top_agents(self, n: int = 10, since: Optional[float] = None) -> list[dict]:
        """Get top agents by request count.

        Args:
            n: Number of top agents to return.
            since: Only consider records after this timestamp.

        Returns:
            List of dicts with 'agent_id' and 'count'.
        """
        records = self._filter(since)
        counter = Counter(r.agent_id for r in records)
        return [
            {"agent_id": agent, "count": count}
            for agent, count in counter.most_common(n)
        ]

    def top_models(self, n: int = 10, since: Optional[float] = None) -> list[dict]:
        """Get top models by request count.

        Args:
            n: Number of top models to return.
            since: Only consider records after this timestamp.

        Returns:
            List of dicts with 'model' and 'count'.
        """
        records = self._filter(since)
        counter = Counter(r.model for r in records)
        return [
            {"model": model, "count": count}
            for model, count in counter.most_common(n)
        ]

    def error_rate(self, since: Optional[float] = None) -> dict:
        """Calculate error rate (4xx and 5xx responses).

        Args:
            since: Only consider records after this timestamp.

        Returns:
            Dict with total, errors, and error_rate.
        """
        records = self._filter(since)
        total = len(records)
        if total == 0:
            return {"total": 0, "errors": 0, "error_rate": 0.0}

        errors = sum(1 for r in records if r.status >= 400)
        return {
            "total": total,
            "errors": errors,
            "error_rate": round(errors / total, 4),
        }

    def latency_p50_p99(self, since: Optional[float] = None) -> dict:
        """Calculate p50 and p99 latency percentiles.

        Args:
            since: Only consider records after this timestamp.

        Returns:
            Dict with p50 and p99 latency values in milliseconds.
        """
        records = self._filter(since)
        if not records:
            return {"p50": 0.0, "p99": 0.0}

        latencies = sorted(r.latency_ms for r in records)
        n = len(latencies)

        p50_idx = int(n * 0.50)
        p99_idx = min(int(n * 0.99), n - 1)

        return {
            "p50": round(latencies[p50_idx], 2),
            "p99": round(latencies[p99_idx], 2),
        }
