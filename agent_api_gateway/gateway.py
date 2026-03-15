"""Core API Gateway — orchestrates auth, rate limiting, routing, and analytics."""

from __future__ import annotations

import time
import uuid
from typing import Any, Callable, Optional

from agent_api_gateway.auth import AuthManager
from agent_api_gateway.rate_limiter import RateLimiter
from agent_api_gateway.router import RequestRouter
from agent_api_gateway.logger import RequestLogger
from agent_api_gateway.cost_tracker import CostTracker
from agent_api_gateway.analytics import UsageAnalytics


class APIGateway:
    """Main API Gateway that ties together all subsystems.

    Provides a unified interface for registering routes, handling
    requests through the full auth/rate-limit/route pipeline,
    and managing the gateway lifecycle.
    """

    def __init__(
        self,
        host: str = "0.0.0.0",
        port: int = 8080,
        rate_limit: int = 60,
        rate_window: float = 60.0,
    ) -> None:
        self.host = host
        self.port = port
        self._running = False

        self.auth = AuthManager()
        self.rate_limiter = RateLimiter(
            max_requests=rate_limit, window_seconds=rate_window
        )
        self.router = RequestRouter()
        self.logger = RequestLogger()
        self.cost_tracker = CostTracker()
        self.analytics = UsageAnalytics()

    def register_route(
        self,
        pattern: str,
        handler: Optional[Callable] = None,
        upstream_url: Optional[str] = None,
        methods: Optional[list[str]] = None,
        metadata: Optional[dict] = None,
    ) -> None:
        """Register a route on the gateway.

        Args:
            pattern: URL pattern (supports {param} and * wildcards).
            handler: Local callable to handle the route.
            upstream_url: Upstream service URL to proxy to.
            methods: Allowed HTTP methods.
            metadata: Route metadata.
        """
        self.router.add_route(
            pattern=pattern,
            handler=handler,
            upstream_url=upstream_url,
            methods=methods,
            metadata=metadata,
        )

    async def handle_request(
        self,
        path: str,
        method: str = "GET",
        headers: Optional[dict[str, str]] = None,
        body: Any = None,
        api_key: Optional[str] = None,
    ) -> dict:
        """Process a request through the full gateway pipeline.

        Pipeline: auth -> rate limit -> route -> log -> analytics.

        Args:
            path: Request path.
            method: HTTP method.
            headers: Request headers.
            body: Request body.
            api_key: API key for authentication.

        Returns:
            Response dict with status, headers, and body.
        """
        request_id = uuid.uuid4().hex
        start_time = time.time()
        client_id = "anonymous"

        # --- Authentication ---
        if api_key:
            valid, key_id, error = self.auth.validate_key(api_key)
            if not valid:
                return {
                    "status": 401,
                    "headers": {},
                    "body": {"error": error or "unauthorized"},
                    "request_id": request_id,
                }
            client_id = key_id or "unknown"

        # --- Rate Limiting ---
        allowed, remaining = self.rate_limiter.sliding_window(client_id)
        if not allowed:
            latency = (time.time() - start_time) * 1000
            self.analytics.record(
                agent_id=client_id,
                model="",
                path=path,
                status=429,
                latency_ms=latency,
            )
            return {
                "status": 429,
                "headers": {
                    "X-RateLimit-Remaining": str(remaining),
                    "Retry-After": "60",
                },
                "body": {"error": "rate limit exceeded"},
                "request_id": request_id,
            }

        # --- Log Request ---
        self.logger.log_request(
            request_id=request_id,
            client_id=client_id,
            method=method,
            path=path,
            headers=headers,
            body=body,
        )

        # --- Routing ---
        match = self.router.match_route(path, method)
        if match is None:
            latency = (time.time() - start_time) * 1000
            self.logger.log_response(
                request_id=request_id, status=404, latency_ms=latency
            )
            self.analytics.record(
                agent_id=client_id,
                model="",
                path=path,
                status=404,
                latency_ms=latency,
            )
            return {
                "status": 404,
                "headers": {"X-RateLimit-Remaining": str(remaining)},
                "body": {"error": "route not found"},
                "request_id": request_id,
            }

        response = await self.router.forward_request(
            match=match,
            method=method,
            headers=headers,
            body=body,
        )

        # --- Log Response ---
        latency = (time.time() - start_time) * 1000
        self.logger.log_response(
            request_id=request_id,
            status=response.get("status", 500),
            headers=response.get("headers"),
            body=response.get("body"),
            latency_ms=latency,
        )

        # --- Analytics ---
        model = ""
        if isinstance(body, dict):
            model = body.get("model", "")

        self.analytics.record(
            agent_id=client_id,
            model=model,
            path=path,
            status=response.get("status", 500),
            latency_ms=latency,
        )

        response["request_id"] = request_id
        response.setdefault("headers", {})["X-RateLimit-Remaining"] = str(remaining)
        return response

    def start(self) -> None:
        """Start the API gateway.

        In a production deployment, this would start an ASGI server.
        Currently marks the gateway as running.
        """
        self._running = True
        print(f"API Gateway started on {self.host}:{self.port}")

    def stop(self) -> None:
        """Stop the API gateway."""
        self._running = False
        print("API Gateway stopped")

    @property
    def is_running(self) -> bool:
        return self._running
