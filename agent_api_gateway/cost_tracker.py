"""Cost tracking for AI agent API usage."""

from __future__ import annotations

import time
from collections import defaultdict
from dataclasses import dataclass
from threading import Lock
from typing import Optional


@dataclass
class CostEntry:
    """A single cost record."""

    timestamp: float
    agent_id: str
    model: str
    cost: float
    input_tokens: int = 0
    output_tokens: int = 0
    request_id: Optional[str] = None
    metadata: dict = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.metadata is None:
            self.metadata = {}


class CostTracker:
    """Tracks API usage costs per agent and model.

    Thread-safe cost recording with budget enforcement
    and per-agent/per-model breakdowns.
    """

    def __init__(self) -> None:
        self._entries: list[CostEntry] = []
        self._budgets: dict[str, float] = {}
        self._lock = Lock()

    def set_budget(self, agent_id: str, budget: float) -> None:
        """Set a spending budget for an agent.

        Args:
            agent_id: The agent identifier.
            budget: Maximum allowed spend.
        """
        with self._lock:
            self._budgets[agent_id] = budget

    def record_cost(
        self,
        agent_id: str,
        model: str,
        cost: float,
        input_tokens: int = 0,
        output_tokens: int = 0,
        request_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> CostEntry:
        """Record a cost entry.

        Args:
            agent_id: The agent that incurred the cost.
            model: The model used.
            cost: Dollar cost of the request.
            input_tokens: Number of input tokens.
            output_tokens: Number of output tokens.
            request_id: Associated request ID.
            metadata: Additional metadata.

        Returns:
            The created CostEntry.
        """
        entry = CostEntry(
            timestamp=time.time(),
            agent_id=agent_id,
            model=model,
            cost=cost,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            request_id=request_id,
            metadata=metadata or {},
        )

        with self._lock:
            self._entries.append(entry)

        return entry

    def get_total(
        self,
        since: Optional[float] = None,
    ) -> float:
        """Get total cost, optionally since a timestamp.

        Args:
            since: Only count costs after this Unix timestamp.

        Returns:
            Total cost in dollars.
        """
        with self._lock:
            return sum(
                e.cost for e in self._entries
                if since is None or e.timestamp >= since
            )

    def get_by_agent(self, since: Optional[float] = None) -> dict[str, float]:
        """Get costs broken down by agent.

        Args:
            since: Only count costs after this Unix timestamp.

        Returns:
            Dict mapping agent_id to total cost.
        """
        totals: dict[str, float] = defaultdict(float)
        with self._lock:
            for e in self._entries:
                if since and e.timestamp < since:
                    continue
                totals[e.agent_id] += e.cost
        return dict(totals)

    def get_by_model(self, since: Optional[float] = None) -> dict[str, float]:
        """Get costs broken down by model.

        Args:
            since: Only count costs after this Unix timestamp.

        Returns:
            Dict mapping model name to total cost.
        """
        totals: dict[str, float] = defaultdict(float)
        with self._lock:
            for e in self._entries:
                if since and e.timestamp < since:
                    continue
                totals[e.model] += e.cost
        return dict(totals)

    def budget_check(self, agent_id: str) -> tuple[bool, dict]:
        """Check if an agent is within budget.

        Args:
            agent_id: The agent to check.

        Returns:
            Tuple of (within_budget, info_dict).
            info_dict contains spent, budget, and remaining.
        """
        with self._lock:
            budget = self._budgets.get(agent_id)
            spent = sum(e.cost for e in self._entries if e.agent_id == agent_id)

        if budget is None:
            return True, {"spent": spent, "budget": None, "remaining": None}

        remaining = budget - spent
        return remaining > 0, {
            "spent": round(spent, 6),
            "budget": budget,
            "remaining": round(max(0, remaining), 6),
        }
