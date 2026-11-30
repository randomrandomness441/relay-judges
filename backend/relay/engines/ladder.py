"""Finding a child's level on one idea, quickly. Pure rules: state in, new state out.

    right first time      go up a level (done after level 4)
    right after a hint    this is the child's level: stop
    wrong                 hint, then two choices, then the answer and one level down
    never repeats a level, and asks at most four questions

The saved level is the highest answered alone. Questions come from seed/levels_hi.json; no AI picks them.
"""
import copy
import json
from functools import lru_cache

from .. import config

LIMIT = 4
START = {"help": 1, "watch": 2, "good": 3}  # when the child has no saved level, from the red / yellow / green rating


@lru_cache(maxsize=1)
def bank() -> dict:
    data = json.loads((config.SEED_DIR / "levels_hi.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if k != "note"}


def start_level(saved: int | None, rating: str | None) -> int:
    return max(1, min(4, saved)) if saved is not None else START.get(rating or "", 2)


def start(concept: str, level: int) -> dict:
    return {"concept": concept, "level": level, "tries": 0, "asked": [], "alone": 0, "helped": 0, "done": False}


def item(state: dict) -> dict:
    idea = bank()[state["concept"]]
    return {**idea["levels"][state["level"] - 1], "idea": idea["idea"], "story": idea["story"]}


def answer(state: dict, correct: bool) -> tuple[dict, str]:
    """(new state, what the teacher does next): "up" | "stay" | "hint" | "choices" | "down"."""
    state = copy.deepcopy(state)
    level = state["level"]
    if not correct and state["tries"] < 2:
        state["tries"] += 1
        return state, "hint" if state["tries"] == 1 else "choices"
    state["asked"].append(level)
    if correct and state["tries"] == 0:
        state["alone"] = max(state["alone"], level)
        event, following = "up", level + 1
    elif correct:
        state["helped"] = max(state["helped"], level)
        event, following = "stay", None
    else:
        event, following = "down", level - 1
    state["tries"] = 0
    if following is None or not 1 <= following <= 4 or following in state["asked"] or len(state["asked"]) >= LIMIT:
        state["done"] = True
    else:
        state["level"] = following
    return state, event


def result(state: dict) -> int | None:
    """The level to save, or None if nothing was answered."""
    if not state["asked"]:
        return None
    return state["alone"] or max(0, state["helped"] - 1)
