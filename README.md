# Island supplies: HTN planning project

Python 3.10+ and the standard library only. Run commands from this project directory. No installation, external services, or graphics are needed.

Both the world simulator and the **HTN planner** are complete—covering compound tasks, ordered alternative methods, recursive state simulation, backtracking, cycle/depth protection, decision & state traces, a non-backtracking greedy comparison, and extension missions.

## Run the project

```sh
python --version
python -m htn_starter.demo
python -m unittest discover -s tests -v
python -m htn_starter.runner
python -m htn_starter.runner --steps scenarios/02_bridge_repair.json
python -m htn_starter.runner --greedy scenarios/02_bridge_repair.json
python -m htn_starter.runner --mission repair_bridge_and_return scenarios/05_camp_store.json
python -m htn_starter.runner --mission secure_bridge_and_supplies --steps scenarios/custom_scenarios/conflicting_goals.json
```

The demo (`htn_starter.demo`) manually executes a short action sequence for illustration. The test suite runs **19 unit tests** (11 simulator tests + 8 planner/acceptance tests) with **0 skipped**. The runner (`htn_starter.runner`) exits `0` for a validated plan or expected failure, and `1` for invalid input, an invalid plan, or a result disagreeing with scenario expectations.

## Implemented modules

- `htn_starter/world.py`: immutable `State` dataclass, state validation, readable display, and mission goal predicates (`mission_success`, `repair_bridge_success`, `secure_bridge_and_supplies_success`).
- `htn_starter/actions.py`: all eight primitive actions and the `ACTIONS` registry.
- `htn_starter/domain.py`: compound task hierarchy and ordered `Method` functions in `METHODS`.
- `htn_starter/planner.py`: recursive HTN planner (`plan`) with backtracking, cycle/depth bounds, and trace recording, plus non-backtracking `plan_greedy`.
- `htn_starter/scenarios.py`, `scenarios/`, and `scenarios/custom_scenarios/`: strict JSON loader, the seven public scenarios, and three custom edge-case scenarios.
- `htn_starter/trace.py`: trace storage and formatting (`expand`, `method`, `condition_failed`, `backtrack`, `plan`).
- `htn_starter/validation.py`: independent replay and goal checking (`validate_plan`).
- `htn_starter/demo.py`, `htn_starter/runner.py`, and `tests/`: manual simulation demo, CLI runner (with `--mission`, `--greedy`, and `--steps`), and simulator/planner test suites.

## Complete world rules

Locations are `camp`, `riverbank`, and `island`. Camp and riverbank are directly connected. The riverbank and island can be crossed only using a usable bridge or a raft on your side. Materials are limited; there is no carrying limit and no replenishment.

State fields are `location`, inventory counts `wood` and `rope`, camp-store counts `store_wood` and `store_rope`, boolean `bridge_usable`, `raft_location` (`null`, `riverbank`, or `island` in JSON), and boolean `supplies_collected`. Counts must be nonnegative integers. The primary mission (`retrieve_supplies`) succeeds only when the character is at camp **and** supplies are collected.

| Action | Preconditions | Effects |
| --- | --- | --- |
| `gather_materials` | At camp; store contains wood or rope | Transfer all store materials to inventory; empty store |
| `move_to_riverbank` | At camp | Move to riverbank |
| `move_to_camp` | At riverbank | Move to camp |
| `repair_bridge` | At riverbank; bridge broken; at least 2 wood | Consume 2 wood; make bridge usable |
| `build_raft` | At riverbank; no raft anywhere; at least 1 wood and 1 rope | Consume 1 wood and 1 rope; put raft at riverbank |
| `cross_bridge` | At riverbank or island; bridge usable | Move to opposite side; consume nothing; raft stays where it is |
| `cross_raft` | At riverbank or island; raft on same side | Move character and raft to opposite side; consume nothing |
| `collect_supplies` | On island; at least 1 rope; supplies not collected | Mark supplies collected; keep the rope |

Every action checks all its preconditions before applying effects, returns a new `State` on success, and raises `ActionError` with a reason on failure. Input states never change, including after a failure.

## Task hierarchy, planner, and backtracking

1. **`htn_starter/domain.py`**: defines compound tasks (`retrieve_supplies`, `prepare_resources`, `reach_riverbank`, `reach_island`, `return_to_camp`, `repair_bridge_and_return`, `ensure_bridge_usable`, and `secure_bridge_and_supplies`). Methods inspect the current `State` and return an ordered subtask list (or `[]` when no work is needed, or `None` when inapplicable) without mutating or simulating state. In `reach_island`, `build_new_raft_and_cross` is intentionally ordered **before** `repair_bridge_and_cross`.
2. **`htn_starter/planner.py`**: `plan(state, tasks, trace)` recursively expands compound tasks, simulates primitive actions via `apply_action`, preserves input `state` and `tasks`, treats `[]` as a valid empty plan (distinct from `None` failure and distinct from mission goal satisfaction), and guards against cycles (`(state, tuple(tasks))` visited set) and deep recursion (`DEFAULT_MAX_DEPTH = 64`).
3. **`tests/test_planner.py`**: verifies all 7 public scenarios via `validate_plan`, Scenario 02 backtracking traces, empty/unknown/impossible tasks, input immutability, cycle/depth bounds, greedy comparison, custom edge cases, and extension missions.

### Backtracking example (Scenario 02 — the "rope trap")

In `scenarios/02_bridge_repair.json` (`camp`, broken bridge, no raft, `2 wood`, `1 rope`), `build_new_raft_and_cross` is tried before bridge repair. Building the raft is locally legal but consumes the only rope, causing `collect_supplies` to fail on the island. Because `State` is immutable, backtracking restores the pre-choice state (`2 wood, 1 rope`) and finds bridge repair, which preserves the rope:

```text
[expand] retrieve_supplies
[method] retrieve_supplies -> retrieve_supplies_standard ['prepare_resources', 'reach_island', 'collect_supplies', 'return_to_camp']
  [expand] prepare_resources
  [method] prepare_resources -> skip_gathering []
  [expand] reach_island
  [method] reach_island -> build_new_raft_and_cross ['reach_riverbank', 'build_raft', 'cross_raft']
    [expand] reach_riverbank
    [method] reach_riverbank -> walk_to_riverbank ['move_to_riverbank']
  [condition_failed] collect_supplies: need at least one rope to collect supplies
    [backtrack] reach_riverbank: walk_to_riverbank failed downstream
  [backtrack] reach_island: build_new_raft_and_cross failed downstream
  [method] reach_island -> repair_bridge_and_cross ['reach_riverbank', 'repair_bridge', 'cross_bridge']
    [expand] reach_riverbank
    [method] reach_riverbank -> walk_to_riverbank ['move_to_riverbank']
  [expand] return_to_camp
  [method] return_to_camp -> cross_bridge_to_camp ['cross_bridge', 'move_to_camp']
[plan] ['move_to_riverbank', 'repair_bridge', 'cross_bridge', 'collect_supplies', 'cross_bridge', 'move_to_camp']
```

### Public scenarios

All begin at camp without collected supplies. The store is empty and no raft exists except where stated.

| File in `scenarios/` | Initial resources and infrastructure | Expected | Result |
| --- | --- | --- | --- |
| `01_working_bridge.json` | Usable bridge; 0 wood, 1 rope | Solvable | Valid 5-action plan |
| `02_bridge_repair.json` | Broken bridge; 2 wood, 1 rope | Solvable via repair | Backtracks from raft → valid 6-action repair plan |
| `03_new_raft.json` | Broken bridge; 1 wood, 2 rope | Solvable via raft | Valid 6-action raft plan |
| `04_insufficient_rope.json` | Broken bridge; 1 wood, 1 rope | Impossible | `None` (raft leaves 0 rope; repair needs 2 wood) |
| `05_camp_store.json` | Broken bridge; inventory 0 wood, 1 rope; store 2 wood | Solvable | Gathers wood, backtracks from raft → valid 7-action plan |
| `06_no_rope.json` | Usable bridge; no materials anywhere | Impossible | `None` (`collect_supplies` needs ≥ 1 rope) |
| `07_existing_raft.json` | Broken bridge; raft at riverbank; 0 wood, 1 rope | Solvable | Valid 5-action plan using existing raft |

### Custom scenarios (`scenarios/custom_scenarios/`)

Kept inside a subfolder so `scenarios/*.json` preserves the seven-file public inventory check in `tests/test_simulator.py`:

| File in `scenarios/custom_scenarios/` | Purpose | Result |
| --- | --- | --- |
| `riverbank_forgot_wood.json` | Starts at `riverbank` (`0 wood, 1 rope`, `store_wood=2`, broken bridge) | Double backtrack: returns to camp to gather wood, then avoids rope trap (8 actions) |
| `stranded_raft.json` | Starts at `camp` (`1 wood, 2 rope`, broken bridge, `raft_location="island"`) | `None` (cannot cross an island-side raft or build a second raft) |
| `conflicting_goals.json` | Starts at `camp` (`2 wood, 2 rope`, broken bridge) for `secure_bridge_and_supplies` | `retrieve_supplies` succeeds via raft (`1 wood` left), fails `ensure_bridge_usable`, backtracks to repair bridge |

## Greedy comparison and extension missions

- **Greedy baseline (`plan_greedy`):** Uses the exact same `METHODS` and preference order as `plan`, but commits to the first applicable method without backtracking. On `02_bridge_repair.json`, `plan_greedy` commits to `build_new_raft_and_cross`, fails at `collect_supplies` (`need at least one rope`), and returns `None`—demonstrating that local method feasibility does not guarantee global mission success.
- **Second mission (`repair_bridge_and_return`):** Added via domain methods in `domain.py` and goal predicate `repair_bridge_success` in `world.py` **without modifying the planner search algorithm**. Tested across an already usable bridge (`[]` at camp, or returning from island), camp store materials, and insufficient wood (`None`).
- **Third mission & satisficing demo:** `secure_bridge_and_supplies` (`["retrieve_supplies", "ensure_bridge_usable", "return_to_camp"]`, goal `secure_bridge_and_supplies_success`) demonstrates cross-task backtracking on `conflicting_goals.json`, while `test_satisficing_not_shortest` confirms HTN returns the first valid plan matching its method rules (6 steps including `gather_materials` when `bridge_usable=True, rope=1, store_wood=2`) rather than guaranteeing the shortest plan (5 steps).

## Verification

Running `python -m unittest discover -s tests -v` executes all **19 tests** (`SimulatorTests`: 11, `PlannerTests`: 8) and passes with **0 skipped**.

