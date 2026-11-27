"""TODO: recursive HTN planning with backtracking.
"""
from .world import State
from .trace import Trace


def plan(state: State, tasks: list[str], trace: Trace) -> list[str] | None:
    raise NotImplementedError(
        "TODO: implement methods in htn_starter/domain.py and "
        "recursive planning/backtracking in htn_starter/planner.py"
    )
