"""Scored question chooser for the Relay Run.

Keeps the state shape of `engines.run` (so `current`, `sample_answer` and `summary` work on it), but
picks each next question by score instead of walking a fixed ladder:

    P     = 1 / (1 + e^-(S - D))                  chance of a correct answer
    fit   = e^-((P - 0.78) / 0.10)^2              best when the chance is 78%
    score = 0.5*fit + 0.3*mistake + 0.2*due - 0.5*seen

After an answer (r = 1 right, 0.5 right after a story, 0 wrong):

    S += 0.4 * (r - P)
    D -= K * (r - P),   K = 0.4 / (1 + answers_so_far / 20)

The weights are starting guesses, not fitted to data. D is only learnt within one session.
"""
import copy
import math

from . import run as run_engine
from . import text as T
from .curriculum import Curriculum

TARGET, WIDTH = 0.78, 0.10
WEIGHTS = {"fit": 0.5, "mistake": 0.3, "due": 0.2, "seen": -0.5}
DIFFICULTY = {1: -1.5, 2: -0.5, 3: 0.5, 4: 1.5}  # the author's rung is the starting guess
SKILL_STEP = 0.4
MASTERED_RUNG = 3


def chance(skill: float, difficulty: float) -> float:
    return 1 / (1 + math.exp(difficulty - skill))


def fit(p: float) -> float:
    return math.exp(-(((p - TARGET) / WIDTH) ** 2))


def item_step(answers: int) -> float:
    return 0.4 / (1 + answers / 20)


def starting_skill(level: int) -> float:
    """Call or mastery level 0..4 to a skill of -0.5..1.5."""
    return -0.5 + 0.5 * level


def start(cur: Curriculum, today_levels: dict[str, int], due_levels: dict[str, int]) -> dict:
    base = run_engine.start(cur, today_levels, due_levels)
    queue = [q for q in base["queue"] if q["kind"] != "stretch"]
    queued = {q["concept_id"] for q in queue}
    queue += [{"concept_id": c, "kind": "stretch", "start": MASTERED_RUNG}
              for c in base["reserve"] if c not in queued]
    levels = {**due_levels, **today_levels}
    state = {"chooser": "scored", "queue": queue, "reserve": base["reserve"], "index": 0, "asked": 0, "results": {},
             "done": False, "last": None, "rung": 1, "misses": 0, "english_nudge": False,
             "skill": {q["concept_id"]: starting_skill(levels.get(q["concept_id"], 1)) for q in queue},
             "items": {}, "seen": [], "pick": None}
    _choose(cur, state)
    return state


def candidates(state: dict) -> list[tuple[int, int]]:
    """(queue index, rung) pairs still worth asking.

    Today's gaps and due reviews come first. Only if they run out before the minimum number of
    questions do harder and already-mastered ones join.
    """
    def open_rungs(entry, floor=1):
        result = state["results"].get(entry["concept_id"], {"height": 0, "weak": False})
        if result["weak"]:
            return []
        return range(max(floor, result["height"] + 1), 5)

    main = [(i, r) for i, e in enumerate(state["queue"]) if e["kind"] != "stretch"
            and state["results"].get(e["concept_id"], {}).get("height", 0) < MASTERED_RUNG
            for r in open_rungs(e)]
    if main or state["asked"] >= run_engine.MIN_QUESTIONS:
        return main
    return [(i, r) for i, e in enumerate(state["queue"])
            for r in open_rungs(e, MASTERED_RUNG if e["kind"] == "stretch" else 1)]


def score(state: dict, index: int, rung: int) -> dict:
    entry = state["queue"][index]
    cid = entry["concept_id"]
    key = f"{cid}:r{rung}"
    difficulty = state["items"].get(key, {}).get("d", DIFFICULTY[rung])
    p = chance(state["skill"][cid], difficulty)
    parts = {"fit": fit(p), "mistake": int(state["results"].get(cid, {}).get("misses", 0) > 0),
             "due": int(entry["kind"] != "stretch"), "seen": int(key in state["seen"])}
    return {"concept_id": cid, "rung": rung, "index": index, "skill": round(state["skill"][cid], 2),
            "difficulty": round(difficulty, 2), "p": round(p, 2), **{k: round(v, 2) for k, v in parts.items()},
            "score": round(sum(WEIGHTS[k] * v for k, v in parts.items()), 3)}


def _choose(cur, state):
    pool = candidates(state) if state["asked"] < run_engine.MAX_QUESTIONS else []
    if not pool:
        state["done"] = True
        return
    ranked = sorted((score(state, i, r) for i, r in pool), key=lambda s: (-s["score"], s["index"], s["rung"]))
    best = ranked[0]
    entry = state["queue"][best["index"]]
    state.update(index=best["index"], rung=best["rung"])
    state["results"].setdefault(best["concept_id"],
                                {"height": 0, "tries": 0, "misses": 0, "weak": False, "kind": entry["kind"]})
    state["pick"] = {"top": ranked[:3], "options": len(ranked)}


def answer(cur: Curriculum, state: dict, said: str, correct: bool | None = None) -> dict:
    if state["done"]:
        return state
    state = copy.deepcopy(state)
    question = run_engine.current(cur, state)
    cid, rung = question["concept_id"], question["rung"]
    item = cur.bank[cid]["run"][f"r{rung}"]
    ok = run_engine.judge(item, said) if correct is None else correct
    english = T.is_english(said)
    result = state["results"][cid]
    last = {"concept_id": cid, "rung": rung, "q": item["q"], "answer": said, "correct": ok, "english_ok": english,
            "story": None, "say_english": None}
    if ok and not english and not state["english_nudge"]:
        # Right idea in Hindi: one free retry in English.
        state["english_nudge"] = True
        last["say_english"] = cur.bank[cid]["model_sentence_en"]
        state["last"] = last
        return state
    state["english_nudge"] = False

    key = f"{cid}:r{rung}"
    stats = state["items"].get(key, {"d": DIFFICULTY[rung], "n": 0})
    p = chance(state["skill"][cid], stats["d"])
    r = 0.0 if not ok else 0.5 if result["misses"] else 1.0
    state["skill"][cid] += SKILL_STEP * (r - p)
    state["items"][key] = {"d": stats["d"] - item_step(stats["n"]) * (r - p), "n": stats["n"] + 1}
    state["seen"].append(key)

    state["asked"] += 1
    result["tries"] += 1
    if ok:
        result["height"] = max(result["height"], rung)
    else:
        result["misses"] += 1
        last["story"] = cur.bank[cid]["story_hi"]
        result["weak"] = result["misses"] >= 2
    state["last"] = last
    _choose(cur, state)
    return state
