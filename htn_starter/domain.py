"""TODO: design compound tasks and ordered alternative methods.
"""
from typing import Callable
from .world import State

Method = Callable[[State], list[str] | None]

# TODO: write your method functions and register them in preference order.
METHODS: dict[str, list[Method]] = {
    "retrieve_supplies": [],
    "reach_island": [],
    "prepare_resources": [],
    "return_to_camp": [],
}
