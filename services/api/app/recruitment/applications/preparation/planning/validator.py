"""Workflow Plan DAG validation and cycle detection."""

from __future__ import annotations

import logging
from typing import Any
from app.recruitment.applications.preparation.errors import PlanValidationError

logger = logging.getLogger("autonom.recruitment.applications.preparation.planning.validator")


class PlanValidator:
    """Validates workflow plans, step dependencies, and acyclicity."""

    def validate_dag(self, steps: list[dict[str, Any]]) -> bool:
        """Ensures step dependency graph is a valid Directed Acyclic Graph (DAG)."""
        step_keys = {s["step_key"] for s in steps}

        # 1. Missing dependency check
        for step in steps:
            for dep in step.get("dependencies", []):
                if dep not in step_keys:
                    raise PlanValidationError(
                        f"Step '{step['step_key']}' depends on missing step '{dep}'."
                    )

        # 2. Cycle detection via DFS
        adj: dict[str, list[str]] = {s["step_key"]: s.get("dependencies", []) for s in steps}
        visited: dict[str, int] = {}  # 0 = unvisited, 1 = visiting, 2 = visited

        def dfs(node: str) -> None:
            visited[node] = 1
            for neighbor in adj.get(node, []):
                state = visited.get(neighbor, 0)
                if state == 1:
                    raise PlanValidationError(
                        f"Cycle detected in workflow plan involving steps '{node}' and '{neighbor}'."
                    )
                if state == 0:
                    dfs(neighbor)
            visited[node] = 2

        for step_key in step_keys:
            if visited.get(step_key, 0) == 0:
                dfs(step_key)

        return True


plan_validator = PlanValidator()
