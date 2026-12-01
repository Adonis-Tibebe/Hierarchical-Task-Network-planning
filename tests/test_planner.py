"""Acceptance and contract tests for the HTN planner."""
from dataclasses import asdict
from pathlib import Path
import unittest
from unittest.mock import patch

from htn_starter.domain import METHODS
from htn_starter.planner import plan, plan_greedy
from htn_starter.scenarios import load_scenario
from htn_starter.trace import Trace
from htn_starter.validation import validate_plan
from htn_starter.world import State, mission_success, repair_bridge_success

SCENARIOS_DIR = Path(__file__).resolve().parents[1] / "scenarios"


class PlannerTests(unittest.TestCase):
    def test_public_scenarios(self):
        paths = sorted(SCENARIOS_DIR.glob("*.json"))
        self.assertEqual(len(paths), 7)
        for path in paths:
            scenario = load_scenario(path)
            with self.subTest(scenario=scenario.name):
                trace = Trace()
                tasks = ["retrieve_supplies"]
                result = plan(scenario.state, tasks, trace)
                self.assertEqual(tasks, ["retrieve_supplies"])
                if scenario.expected_solvable:
                    self.assertIsNotNone(result)
                    final_state = validate_plan(scenario.state, result)
                    self.assertTrue(mission_success(final_state))
                else:
                    self.assertIsNone(result)
                self.assertTrue(any(line.startswith("[plan]") for line in trace.lines))

    def test_backtracking_trace(self):
        scenario = load_scenario(SCENARIOS_DIR / "02_bridge_repair.json")
        trace = Trace()
        result = plan(scenario.state, ["retrieve_supplies"], trace)
        self.assertIsNotNone(result)
        final_state = validate_plan(scenario.state, result)
        self.assertTrue(mission_success(final_state))
        self.assertIn("repair_bridge", result)
        self.assertNotIn("build_raft", result)

        rendered = trace.render()
        raft_idx = rendered.index("build_new_raft_and_cross")
        repair_idx = rendered.index("repair_bridge_and_cross")
        self.assertLess(raft_idx, repair_idx)
        self.assertIn("[condition_failed] collect_supplies:", rendered)
        self.assertIn("[backtrack] reach_island: build_new_raft_and_cross failed downstrea", rendered)

    def test_planner_contract(self):
        # Empty task list returns [] even when mission_success is False.
        start = State(wood=1, rope=1)
        empty_tasks: list[str] = []
        result = plan(start, empty_tasks, Trace())
        self.assertEqual(result, [])
        self.assertIsNotNone(result)
        self.assertFalse(mission_success(start))

        # Unknown and impossible tasks return None without mutating inputs.
        for bad_tasks in (["fly_to_island"], ["collect_supplies"]):
            tasks_copy = list(bad_tasks)
            snapshot = asdict(start)
            trace = Trace()
            self.assertIsNone(plan(start, tasks_copy, trace))
            self.assertEqual(tasks_copy, bad_tasks)
            self.assertEqual(asdict(start), snapshot)
            self.assertIn("[condition_failed]", trace.render())

        # Cycle detection stops infinite method loops cleanly.
        with patch.dict(METHODS, {"loop_task": [lambda _s: ["loop_task"]]}):
            cycle_trace = Trace()
            self.assertIsNone(plan(start, ["loop_task"], cycle_trace))
            self.assertIn("cycle detected", cycle_trace.render())

        # Depth bound stops overly deep expansions cleanly.
        depth_trace = Trace()
        self.assertIsNone(plan(start, ["retrieve_supplies"], depth_trace, max_depth=2))
        self.assertIn("max depth", depth_trace.render())

    def test_greedy_comparison(self):
        # On the rope trap (Scenario 02), both planners choose build_new_raft_and_cross first,
        # but greedy fails because it cannot revisit repair_bridge_and_cross after rope hits 0.
        rope_trap = load_scenario(SCENARIOS_DIR / "02_bridge_repair.json")
        greedy_trace = Trace()
        htn_trace = Trace()

        greedy_plan = plan_greedy(rope_trap.state, ["retrieve_supplies"], greedy_trace)
        htn_plan = plan(rope_trap.state, ["retrieve_supplies"], htn_trace)

        self.assertIsNone(greedy_plan)
        greedy_rendered = greedy_trace.render()
        self.assertIn("build_new_raft_and_cross", greedy_rendered)
        self.assertNotIn("repair_bridge_and_cross", greedy_rendered)
        self.assertNotIn("[backtrack]", greedy_rendered)
        self.assertIn("[condition_failed] collect_supplies:", greedy_rendered)

        self.assertIsNotNone(htn_plan)
        self.assertTrue(mission_success(validate_plan(rope_trap.state, htn_plan)))
        self.assertIn("[backtrack]", htn_trace.render())

        # When the first locally feasible choice stays globally valid (Scenario 03), greedy works.
        new_raft = load_scenario(SCENARIOS_DIR / "03_new_raft.json")
        self.assertEqual(
            plan_greedy(new_raft.state, ["retrieve_supplies"], Trace()),
            plan(new_raft.state, ["retrieve_supplies"], Trace()),
        )

    def test_second_mission(self):
        # 1. Already usable bridge at camp -> empty plan satisfies goal without supplies.
        usable_at_camp = State(bridge_usable=True)
        usable_plan = plan(usable_at_camp, ["repair_bridge_and_return"], Trace())
        self.assertEqual(usable_plan, [])
        final_usable = validate_plan(usable_at_camp, usable_plan, goal=repair_bridge_success)
        self.assertTrue(repair_bridge_success(final_usable))
        self.assertFalse(mission_success(final_usable))

        # Already usable bridge while away from camp -> returns to camp.
        usable_on_island = State(location="island", bridge_usable=True)
        island_return = plan(usable_on_island, ["repair_bridge_and_return"], Trace())
        self.assertEqual(island_return, ["cross_bridge", "move_to_camp"])
        self.assertTrue(
            repair_bridge_success(
                validate_plan(usable_on_island, island_return, goal=repair_bridge_success)
            )
        )

        # 2. Wood in camp store -> gathers, repairs bridge, returns without needing rope.
        store_start = State(store_wood=2, rope=0, bridge_usable=False)
        store_plan = plan(store_start, ["repair_bridge_and_return"], Trace())
        self.assertEqual(
            store_plan,
            ["gather_materials", "move_to_riverbank", "repair_bridge", "move_to_camp"],
        )
        final_store = validate_plan(store_start, store_plan, goal=repair_bridge_success)
        self.assertTrue(repair_bridge_success(final_store))
        self.assertEqual(final_store.wood, 0)

        # 3. Insufficient wood (even with extra rope) -> fails cleanly (None).
        short_wood = State(wood=1, rope=2, bridge_usable=False)
        self.assertIsNone(plan(short_wood, ["repair_bridge_and_return"], Trace()))
