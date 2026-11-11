"""Task Planner and Step Decomposition Engine."""

from dataclasses import dataclass, field
import logging
import time
from typing import Any, Dict, List, Optional

logger = logging.getLogger("antigravity.planner")


@dataclass
class PlanStep:
    id: int
    description: str
    status: str = "pending"  # pending, in_progress, completed, failed
    result: Optional[str] = None
    started_at: Optional[float] = None
    finished_at: Optional[float] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "description": self.description,
            "status": self.status,
            "result": self.result,
        }


class TaskPlanner:
    """Tracks structured multi-step execution plans."""

    def __init__(self, goal: str):
        self.goal = goal
        self.steps: List[PlanStep] = []
        self.current_step_index: int = 0
        self.created_at = time.time()

    def set_steps(self, step_descriptions: List[str]) -> None:
        """Initializes plan steps from descriptions."""
        self.steps = [PlanStep(id=i+1, description=desc) for i, desc in enumerate(step_descriptions)]
        self.current_step_index = 0

    def start_step(self, step_id: int) -> Optional[PlanStep]:
        for step in self.steps:
            if step.id == step_id:
                step.status = "in_progress"
                step.started_at = time.time()
                return step
        return None

    def complete_step(self, step_id: int, result: Optional[str] = None) -> Optional[PlanStep]:
        for step in self.steps:
            if step.id == step_id:
                step.status = "completed"
                step.result = result
                step.finished_at = time.time()
                return step
        return None

    def fail_step(self, step_id: int, error: str) -> Optional[PlanStep]:
        for step in self.steps:
            if step.id == step_id:
                step.status = "failed"
                step.result = error
                step.finished_at = time.time()
                return step
        return None

    def get_progress_summary(self) -> str:
        total = len(self.steps)
        if total == 0:
            return "Executing..."
        completed = sum(1 for s in self.steps if s.status == "completed")
        return f"Step {min(completed + 1, total)} of {total}"

    def to_dict_list(self) -> List[Dict[str, Any]]:
        return [s.to_dict() for s in self.steps]

