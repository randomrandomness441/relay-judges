"""One lesson, taught in order:

    check   a quick question first, to find the starting point (never scored against the child)
    show    the idea told as a story, drawn as it is spoken
    we      one question together
    you     one alone, then "why?"
    stuck   explain another way, then a third way, then give the answer; stop after two ideas in a row
    new     an unseen question with no help: the evidence of learning
    recall  asked again the next day

Pure functions: state in, new state out. Content lives in seed/relay_lessons.json.
"""
import copy
import json
import re
from functools import lru_cache

from .. import config

LESSON_FILE = "relay_lessons.json"
VERSION = 3


@lru_cache(maxsize=1)
def lessons() -> dict:
    """Every lesson, keyed by subject."""
    return json.loads((config.SEED_DIR / LESSON_FILE).read_text(encoding="utf-8"))


def content(subject: str = "sci") -> dict:
    return lessons()[subject]


def step_by_id(step_id: str, subject: str = "sci") -> dict:
    lesson = content(subject)
    return next(s for s in lesson["steps"] + [lesson["recall"]] if s["id"] == step_id)


def start(subject: str = "sci") -> dict:
    first = content(subject)["steps"][0]["id"]
    return {"v": VERSION, "subject": subject, "step": first, "tries": 0, "turn": 0, "results": {}, "feedback": None, "done": False,
            "stopped": False, "failed_in_a_row": 0, "trail": []}


def start_recall(state: dict) -> dict:
    """The next day: one question about yesterday."""
    state = copy.deepcopy(state)
    state.update(step="recall", tries=0, done=False, feedback=None, turn=state["turn"] + 1)
    return state


def question(state: dict) -> dict:
    return step_by_id(state["step"], state["subject"])


def match(options: list[dict], said: str) -> dict | None:
    """The option whose longest keyword was said. Very short keywords must be whole words."""
    clean = " " + " ".join(re.sub(r"[.,!?।'\"“”]", " ", said.lower()).split()) + " "

    def strength(option):
        found = [len(k) for k in (x.lower() for x in option["keys"])
                 if (f" {k} " in clean if len(k) < 3 else k in clean)]
        return max(found, default=0)

    best = max(options, key=strength)
    return best if strength(best) else None


def answer(state: dict, option: dict | None, said: str = "") -> dict:
    """`option` is None when what was said matches nothing: bring the child back, mark nothing."""
    if state["done"]:
        return state
    state = copy.deepcopy(state)
    state["turn"] += 1
    step = question(state)
    said = option["label"] if option else said
    if option is None:
        state["feedback"] = _say("hint", [{"say": "अच्छी बात! वह बाद में। पहले इस सवाल का जवाब सोचो।", "pic": step["pic"]}])
        return _log(state, "x", said, "Off the question: gently bring back. Nothing marked wrong.")
    state["tries"] += 1
    result = state["results"].setdefault(step["id"], {"tries": 0, "ok": False, "first": False})
    result["tries"] = state["tries"]

    if option["ok"]:
        result.update(ok=True, first=state["tries"] == 1)
        state["failed_in_a_row"] = 0
        line = step["praise"] if state["tries"] == 1 else f"अब पकड़ लिया! {step['praise']}"
        state["feedback"] = _say("good", [{"say": line, "pic": step["pic"]}])
        _log(state, "ok", said, "Right: praise what was done, move on.")
        return _next(state)

    if step["id"] == "check":
        state["feedback"] = _say("hint", [{"say": "कोई बात नहीं, यही तो आज सीखेंगे।", "pic": step["pic"]}])
        _log(state, "x", said, "Starting point: does not know yet. Teach it.")
        return _next(state)

    if step.get("test"):
        state["feedback"] = _say("fix", step["answer"])
        _log(state, "x", said, "Test question: no help, answer explained, recorded as not yet learnt.")
        return _next(state)

    frames = [{"say": option["say"], "pic": option["pic"]}] if option.get("say") else []
    if state["tries"] <= len(step["help"]):
        state["feedback"] = _say("hint", frames + step["help"][state["tries"] - 1])
        return _log(state, "x", said, f"Stuck: explain it another way (way {state['tries']}), same idea.")

    state["failed_in_a_row"] += 1
    state["feedback"] = _say("fix", step["answer"])
    if state["failed_in_a_row"] >= 2:
        state.update(done=True, stopped=True)
        return _log(state, "end", said, "Two ideas in a row did not land: stop kindly, continue tomorrow.")
    _log(state, "x", said, "Three tries: give the answer and move on. Marked for tomorrow.")
    return _next(state)


def skip(state: dict, said: str = "") -> dict:
    """Words that could not be marked three times: explain the answer, mark it not yet learnt, move on."""
    state = copy.deepcopy(state)
    state["turn"] += 1
    step = question(state)
    if step["id"] != "check":
        state["results"].setdefault(step["id"], {"tries": 3, "ok": False, "first": False})
    state["feedback"] = _say("fix", step.get("answer") or [{"say": "कोई बात नहीं, आगे चलकर इसे समझेंगे।", "pic": step["pic"]}])
    _log(state, "x", said, "Not clear three times: explain and move on.")
    return _next(state)


def _say(kind: str, frames: list[dict]) -> dict:
    return {"kind": kind, "frames": frames}


def _next(state: dict) -> dict:
    ids = [s["id"] for s in content(state["subject"])["steps"]]
    if state["step"] == "recall" or state["step"] == ids[-1]:
        state["done"] = True
    else:
        state.update(step=ids[ids.index(state["step"]) + 1], tries=0)
    return state


def _log(state: dict, kind: str, said: str, why: str) -> dict:
    state["trail"].append({"kind": kind, "idea": question(state)["idea"], "said": said, "why": why})
    return state


def learnt(state: dict) -> bool:
    """The unseen question, answered right with no help."""
    return state["results"].get("new", {}).get("ok", False)


def needed_help(state: dict) -> list[str]:
    """Teaching steps that were not right first time, hardest first."""
    ids = [s["id"] for s in content(state["subject"])["steps"] if s["id"] != "check"]
    hit = [i for i in ids if i in state["results"] and not state["results"][i]["first"]]
    return sorted(hit, key=lambda i: (state["results"][i]["ok"], -state["results"][i]["tries"]))


def progress(state: dict | None, subject: str) -> list[dict]:
    """Each idea in the lesson and how it went: "own" first time, "helped", "open" (not yet) or "todo"."""
    out = []
    for step in content(subject)["steps"]:
        if step["id"] == "check":
            continue
        result = (state or {}).get("results", {}).get(step["id"])
        mark = ("todo" if result is None else "own" if result["first"] else "helped" if result["ok"] else "open")
        label = "नया सवाल" if step["id"] == "new" else step["idea"]
        out.append({"id": step["id"], "label": label, "mark": mark, "tries": result["tries"] if result else 0})
    return out
