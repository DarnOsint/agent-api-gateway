"""Request router with pattern matching and forwarding."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

import httpx


@dataclass
class Route:
    """A registered route definition."""

    pattern: str
    handler: Optional[Callable] = None
    upstream_url: Optional[str] = None
    methods: list[str] = field(default_factory=lambda: ["GET", "POST"])
    metadata: dict = field(default_factory=dict)
    _regex: Optional[re.Pattern] = field(default=None, repr=False)

    def __post_init__(self) -> None:
        regex_pattern = self.pattern
        regex_pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", regex_pattern)
        regex_pattern = regex_pattern.replace("*", ".*")
        self._regex = re.compile(f"^{regex_pattern}$")


@dataclass
class MatchResult:
    """Result of a route match."""

    route: Route
    params: dict[str, str]
    path: str


class RequestRouter:
    """Routes incoming requests to handlers or upstream services.

    Supports parameterized paths (e.g., /v1/{agent}/chat),
    wildcard patterns, and HTTP method filtering.
    """

    def __init__(self) -> None:
        self._routes: list[Route] = []

    def add_route(
        self,
        pattern: str,
        handler: Optional[Callable] = None,
        upstream_url: Optional[str] = None,
        methods: Optional[list[str]] = None,
        metadata: Optional[dict] = None,
    ) -> Route:
        """Register a new route.

        Args:
            pattern: URL pattern with optional {param} placeholders or * wildcards.
            handler: Local callable to handle matching requests.
            upstream_url: Upstream URL to forward requests to (used if no handler).
            methods: Allowed HTTP methods (default: GET, POST).
            metadata: Arbitrary metadata.

        Returns:
            The created Route object.
        """
        route = Route(
            pattern=pattern,
            handler=handler,
            upstream_url=upstream_url,
            methods=methods or ["GET", "POST"],
            metadata=metadata or {},
        )
        self._routes.append(route)
        return route

    def match_route(self, path: str, method: str = "GET") -> Optional[MatchResult]:
        """Find the first route matching the given path and method.

        Args:
            path: The request path to match.
            method: The HTTP method.

        Returns:
            A MatchResult if found, None otherwise.
        """
        method = method.upper()
        for route in self._routes:
            if method not in route.methods:
                continue
            if route._regex is None:
                continue
            match = route._regex.match(path)
            if match:
                return MatchResult(
                    route=route,
                    params=match.groupdict(),
                    path=path,
                )
        return None

    async def forward_request(
        self,
        match: MatchResult,
        method: str = "GET",
        headers: Optional[dict[str, str]] = None,
        body: Optional[Any] = None,
        timeout: float = 30.0,
    ) -> dict:
        """Forward a request to the matched route's handler or upstream.

        Args:
            match: The MatchResult from match_route.
            method: HTTP method.
            headers: Request headers.
            body: Request body (dict or string).
            timeout: Request timeout in seconds.

        Returns:
            Response dict with status, headers, and body.
        """
        route = match.route

        if route.handler is not None:
            result = route.handler(
                path=match.path,
                params=match.params,
                method=method,
                headers=headers or {},
                body=body,
            )
            return {
                "status": 200,
                "headers": {},
                "body": result,
            }

        if route.upstream_url is not None:
            target_url = route.upstream_url.rstrip("/") + match.path
            async with httpx.AsyncClient(timeout=timeout) as client:
                response = await client.request(
                    method=method,
                    url=target_url,
                    headers=headers or {},
                    json=body if isinstance(body, dict) else None,
                    content=body if isinstance(body, (str, bytes)) else None,
                )
                return {
                    "status": response.status_code,
                    "headers": dict(response.headers),
                    "body": response.text,
                }

        return {
            "status": 502,
            "headers": {},
            "body": "no handler or upstream configured for this route",
        }
