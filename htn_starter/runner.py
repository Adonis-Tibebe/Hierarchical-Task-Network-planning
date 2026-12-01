"""CLI for the unfinished HTN planner and independent plan validation."""
import argparse
from pathlib import Path
from .actions import apply_action
from .planner import plan, plan_greedy
from .scenarios import load_scenario
from .trace import Trace
from .validation import PlanValidationError, validate_plan
from .world import (
    display,
    mission_success,
    repair_bridge_success,
    secure_bridge_and_supplies_success,
)

DEFAULT = Path(__file__).resolve().parent.parent / "scenarios/02_bridge_repair.json"
MISSIONS = {
    "retrieve_supplies": mission_success,
    "repair_bridge_and_return": repair_bridge_success,
    "secure_bridge_and_supplies": secure_bridge_and_supplies_success,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scenario", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument("--mission", choices=tuple(MISSIONS), default="retrieve_supplies")
    parser.add_argument("--greedy", action="store_true", help="use non-backtracking greedy planner")
    parser.add_argument("--steps", action="store_true", help="print state after each action")
    args = parser.parse_args()
    try:
        scenario = load_scenario(args.scenario)
    except (OSError, ValueError, TypeError) as exc:
        print(f"Scenario error: {exc}")
        return 1
    print(f"Scenario: {scenario.name} (expected solvable: {scenario.expected_solvable})")
    print(display(scenario.state))
    trace = Trace()
    planner_fn = plan_greedy if args.greedy else plan
    try:
        result = planner_fn(scenario.state, [args.mission], trace)
    except NotImplementedError as exc:
        print(f"\nUNFINISHED — {exc}")
        print("Simulator is ready. Passing simulator tests does not verify the unfinished planner.")
        return 2
    finally:
        print(f"\nPlanning trace:\n{trace.render()}")
    if result is None:
        print("Planner reported failure (None).")
        if args.mission == "retrieve_supplies" and not args.greedy:
            return 1 if scenario.expected_solvable else 0
        return 0
    try:
        final = validate_plan(scenario.state, result, goal=MISSIONS[args.mission])
    except PlanValidationError as exc:
        print(f"Invalid plan: {exc}")
        return 1
    print(f"Validated plan: {result}\n{display(final)}")
    if args.steps and result:
        print("\nStep-by-step state trace:")
        step_state = scenario.state
        for idx, action in enumerate(result, 1):
            step_state = apply_action(step_state, action)
            print(f"Step {idx}: {action}\n{display(step_state)}")
            print("\n\n")
    if args.mission == "retrieve_supplies" and not scenario.expected_solvable:
        print("Unexpected success: inspect the scenario's expected result.")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
