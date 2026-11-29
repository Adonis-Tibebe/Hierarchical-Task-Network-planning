"""Recursive HTN planner with simulated execution, backtracking, and trace."""
from .actions import ACTIONS, ActionError, apply_action
from .domain import METHODS
from .trace import Trace
from .world import State

DEFAULT_MAX_DEPTH = 64


def plan(
    state: State,
    tasks: list[str],
    trace: Trace,
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> list[str] | None:
    """Return a valid primitive action sequence for ``tasks``, or ``None``."""
    return _run_planner(state, tasks, trace, allow_backtrack=True, max_depth=max_depth)


def plan_greedy(
    state: State,
    tasks: list[str],
    trace: Trace,
    *,
    max_depth: int = DEFAULT_MAX_DEPTH,
) -> list[str] | None:
    """Greedy baseline: commit to the first applicable method without backtracking."""
    return _run_planner(state, tasks, trace, allow_backtrack=False, max_depth=max_depth)


def _run_planner(
    state: State,
    tasks: list[str],
    trace: Trace,
    *,
    allow_backtrack: bool,
    max_depth: int,
) -> list[str] | None:
    agenda = [(task, 0) for task in tasks]
    result = _search(
        state,
        agenda,
        trace,
        step=0,
        seen=frozenset(),
        max_depth=max_depth,
        allow_backtrack=allow_backtrack,
    )
    trace.record("plan", repr(result) if result is not None else "FAILED (no valid plan)", depth=0)
    return result


def _search(
    state: State,
    agenda: list[tuple[str, int]],
    trace: Trace,
    step: int,
    seen: frozenset[tuple[State, tuple[str, ...]]],
    max_depth: int,
    allow_backtrack: bool,
) -> list[str] | None:
    if step > max_depth:
        trace.record("condition_failed", f"max depth {max_depth} exceeded", depth=0)
        return None

    if not agenda:
        return []  # Empty task list means no work left, not failure.

    # Guard against repeating the exact same (state, remaining tasks) pair.
    key = (state, tuple(name for name, _ in agenda))
    if key in seen:
        trace.record("condition_failed", f"cycle detected at {agenda[0][0]}", depth=agenda[0][1])
        return None
    next_seen = seen | {key}

    (first, task_depth), rest = agenda[0], agenda[1:]

    if first in ACTIONS:
        try:
            next_state = apply_action(state, first)
        except ActionError as exc:
            trace.record("condition_failed", str(exc), depth=task_depth)
            return None
        tail = _search(next_state, rest, trace, step + 1, next_seen, max_depth, allow_backtrack)
        if tail is None:
            return None
        return [first] + tail

    if first in METHODS:
        trace.record("expand", first, depth=task_depth)
        any_applicable = False
        for method in METHODS[first]:
            subtasks = method(state)
            if subtasks is None:
                continue
            any_applicable = True
            trace.record("method", f"{first} -> {method.__name__} {subtasks}", depth=task_depth)
            child_agenda = [(sub, task_depth + 1) for sub in subtasks] + rest
            result = _search(
                state, child_agenda, trace, step + 1, next_seen, max_depth, allow_backtrack
            )
            if result is not None:
                return result
            if not allow_backtrack:
                # Greedy commits to the first applicable method and never revisits alternatives.
                trace.record(
                    "condition_failed",
                    f"{first}: greedy committed to {method.__name__} and stopped",
                    depth=task_depth,
                )
                return None
            trace.record("backtrack", f"{first}: {method.__name__} failed downstream", depth=task_depth)
        if not any_applicable:
            trace.record("condition_failed", f"{first}: no applicable method", depth=task_depth)
        return None

    trace.record("condition_failed", f"unknown task: {first!r}", depth=task_depth)
    return None
