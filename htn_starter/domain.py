"""HTN compound task hierarchy and ordered decomposition methods."""
from typing import Callable
from .world import State

Method = Callable[[State], list[str] | None]


# --- Top-level mission: retrieve_supplies ---

def finish_collected_mission(state: State) -> list[str] | None:
    """Skip gathering and island travel when supplies are already collected."""
    if state.supplies_collected:
        return ["return_to_camp"]
    return None


def retrieve_supplies_standard(state: State) -> list[str] | None:
    """Standard decomposition: prepare, reach island, collect, and return."""
    if not state.supplies_collected:
        return ["prepare_resources", "reach_island", "collect_supplies", "return_to_camp"]
    return None


# --- Resource preparation ---

def gather_at_camp(state: State) -> list[str] | None:
    """Gather materials when at camp and the store is non-empty."""
    if state.location == "camp" and state.store_wood + state.store_rope > 0:
        return ["gather_materials"]
    return None


def skip_gathering(state: State) -> list[str] | None:
    """No gathering needed when store is empty or starting away from camp."""
    if state.location != "camp" or state.store_wood + state.store_rope == 0:
        return []
    return None


def return_to_camp_and_gather(state: State) -> list[str] | None:
    """Fallback when starting at riverbank with needed materials left in camp."""
    if state.location == "riverbank" and state.store_wood + state.store_rope > 0:
        return ["move_to_camp", "gather_materials"]
    return None


# --- Reaching the riverbank ---

def already_at_riverbank(state: State) -> list[str] | None:
    """No movement needed if already at the riverbank."""
    if state.location == "riverbank":
        return []
    return None


def walk_to_riverbank(state: State) -> list[str] | None:
    """Walk from camp to the riverbank."""
    if state.location == "camp":
        return ["move_to_riverbank"]
    return None


# --- Reaching the island (new raft intentionally ordered before bridge repair) ---

def already_on_island(state: State) -> list[str] | None:
    """No crossing needed if already on the island."""
    if state.location == "island":
        return []
    return None


def cross_via_usable_bridge(state: State) -> list[str] | None:
    """Cross immediately if a usable bridge already exists."""
    if state.location in ("camp", "riverbank") and state.bridge_usable:
        return ["reach_riverbank", "cross_bridge"]
    return None


def cross_via_existing_raft(state: State) -> list[str] | None:
    """Cross using a raft that is already waiting at the riverbank."""
    if state.location in ("camp", "riverbank") and state.raft_location == "riverbank":
        return ["reach_riverbank", "cross_raft"]
    return None


def build_new_raft_and_cross(state: State) -> list[str] | None:
    """Preferred construction option: build a raft (1 wood, 1 rope) and cross."""
    if (
        state.location in ("camp", "riverbank")
        and state.raft_location is None
        and state.wood >= 1
        and state.rope >= 1
    ):
        return ["reach_riverbank", "build_raft", "cross_raft"]
    return None


def repair_bridge_and_cross(state: State) -> list[str] | None:
    """Fallback construction option: repair the bridge (2 wood) and cross."""
    if (
        state.location in ("camp", "riverbank")
        and not state.bridge_usable
        and state.wood >= 2
    ):
        return ["reach_riverbank", "repair_bridge", "cross_bridge"]
    return None


# --- Returning to camp ---

def already_at_camp(state: State) -> list[str] | None:
    """No movement needed if already at camp."""
    if state.location == "camp":
        return []
    return None


def walk_from_riverbank(state: State) -> list[str] | None:
    """Walk directly from riverbank back to camp."""
    if state.location == "riverbank":
        return ["move_to_camp"]
    return None


def cross_bridge_to_camp(state: State) -> list[str] | None:
    """Cross the usable bridge from the island, then walk to camp."""
    if state.location == "island" and state.bridge_usable:
        return ["cross_bridge", "move_to_camp"]
    return None


def cross_raft_to_camp(state: State) -> list[str] | None:
    """Cross on the island's raft back to the riverbank, then walk to camp."""
    if state.location == "island" and state.raft_location == "island":
        return ["cross_raft", "move_to_camp"]
    return None


# --- Second mission: repair_bridge_and_return ---

def bridge_already_usable_mission(state: State) -> list[str] | None:
    """If bridge is already usable, only return to camp."""
    if state.bridge_usable:
        return ["return_to_camp"]
    return None


def repair_bridge_mission_standard(state: State) -> list[str] | None:
    """Gather materials if needed, repair the bridge, and return to camp."""
    if not state.bridge_usable:
        return ["prepare_resources", "ensure_bridge_usable", "return_to_camp"]
    return None


def bridge_is_usable(state: State) -> list[str] | None:
    """No bridge work needed when bridge is already usable."""
    if state.bridge_usable:
        return []
    return None


def repair_broken_bridge(state: State) -> list[str] | None:
    """Reach the riverbank and repair the broken bridge."""
    if state.location in ("camp", "riverbank") and not state.bridge_usable and state.wood >= 2:
        return ["reach_riverbank", "repair_bridge"]
    return None


# --- Third mission: secure_bridge_and_supplies ---

def secure_bridge_and_supplies_standard(_state: State) -> list[str] | None:
    """Retrieve supplies and also ensure the bridge is usable before returning."""
    return ["retrieve_supplies", "ensure_bridge_usable", "return_to_camp"]


METHODS: dict[str, list[Method]] = {
    "retrieve_supplies": [
        finish_collected_mission,
        retrieve_supplies_standard,
    ],
    "repair_bridge_and_return": [
        bridge_already_usable_mission,
        repair_bridge_mission_standard,
    ],
    "secure_bridge_and_supplies": [
        secure_bridge_and_supplies_standard,
    ],
    "ensure_bridge_usable": [
        bridge_is_usable,
        repair_broken_bridge,
    ],
    "prepare_resources": [
        gather_at_camp,
        skip_gathering,
        return_to_camp_and_gather,
    ],
    "reach_riverbank": [
        already_at_riverbank,
        walk_to_riverbank,
    ],
    "reach_island": [
        already_on_island,
        cross_via_usable_bridge,
        cross_via_existing_raft,
        build_new_raft_and_cross,
        repair_bridge_and_cross,
    ],
    "return_to_camp": [
        already_at_camp,
        walk_from_riverbank,
        cross_bridge_to_camp,
        cross_raft_to_camp,
    ],
}
