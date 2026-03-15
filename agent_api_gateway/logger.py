"""Request and response logging."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from threading import Lock
from typing import Any, Optional


@dataclass
class LogEntry:
    """A single request/response log entry."""

    timestamp: float
    request_id: str
    client_id: str
    method: str
    path: str
    request_headers: dict = field(default_factory=dict)
    request_body: Any = None
    status: Optional[int] = None
    response_headers: dict = field(default_factory=dict)
    response_body: Any = None
    latency_ms: Optional[float] = None
    error: Optional[str] = None
    metadata: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "timestamp": self.timestamp,
            "request_id": self.request_id,
            "client_id": self.client_id,
            "method": self.method,
            "path": self.path,
            "status": self.status,
            "latency_ms": self.latency_ms,
            "error": self.error,
            "metadata": self.metadata,
        }


class RequestLogger:
    """Thread-safe request/response logger with export capabilities.

    Stores log entries in memory with optional size limits.
    """

    def __init__(self, max_entries: int = 10_000) -> None:
        self._entries: list[LogEntry] = []
        self._max_entries = max_entries
        self._lock = Lock()

    def log_request(
        self,
        request_id: str,
        client_id: str,
        method: str,
        path: str,
        headers: Optional[dict] = None,
        body: Any = None,
        metadata: Optional[dict] = None,
    ) -> LogEntry:
        """Log an incoming request.

        Args:
            request_id: Unique request identifier.
            client_id: Client/API key identifier.
            method: HTTP method.
            path: Request path.
            headers: Request headers.
            body: Request body.
            metadata: Additional metadata.

        Returns:
            The created LogEntry.
        """
        entry = LogEntry(
            timestamp=time.time(),
            request_id=request_id,
            client_id=client_id,
            method=method,
            path=path,
            request_headers=headers or {},
            request_body=body,
            metadata=metadata or {},
        )

        with self._lock:
            self._entries.append(entry)
            if len(self._entries) > self._max_entries:
                self._entries = self._entries[-self._max_entries :]

        return entry

    def log_response(
        self,
        request_id: str,
        status: int,
        headers: Optional[dict] = None,
        body: Any = None,
        latency_ms: Optional[float] = None,
        error: Optional[str] = None,
    ) -> Optional[LogEntry]:
        """Attach response data to an existing log entry.

        Args:
            request_id: The request ID to update.
            status: HTTP response status code.
            headers: Response headers.
            body: Response body.
            latency_ms: Request latency in milliseconds.
            error: Error message if any.

        Returns:
            The updated LogEntry, or None if not found.
        """
        with self._lock:
            for entry in reversed(self._entries):
                if entry.request_id == request_id:
                    entry.status = status
                    entry.response_headers = headers or {}
                    entry.response_body = body
                    entry.latency_ms = latency_ms
                    entry.error = error
                    return entry
        return None

    def get_logs(
        self,
        client_id: Optional[str] = None,
        path: Optional[str] = None,
        status: Optional[int] = None,
        limit: int = 100,
    ) -> list[dict]:
        """Query log entries with optional filters.

        Args:
            client_id: Filter by client ID.
            path: Filter by path prefix.
            status: Filter by status code.
            limit: Maximum entries to return.

        Returns:
            List of log entry dicts.
        """
        with self._lock:
            results = []
            for entry in reversed(self._entries):
                if client_id and entry.client_id != client_id:
                    continue
                if path and not entry.path.startswith(path):
                    continue
                if status and entry.status != status:
                    continue
                results.append(entry.to_dict())
                if len(results) >= limit:
                    break
            return results

    def export(self, format: str = "json") -> str:
        """Export all log entries.

        Args:
            format: Export format — 'json' or 'jsonl'.

        Returns:
            Serialized log data as a string.
        """
        with self._lock:
            entries = [e.to_dict() for e in self._entries]

        if format == "jsonl":
            return "\n".join(json.dumps(e) for e in entries)

        return json.dumps(entries, indent=2)
