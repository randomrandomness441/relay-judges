"""Level-by-level practice inside a child's lesson. The ladder picks questions; the AI is only asked to judge unclear words."""
import re

from sqlmodel import Session

from .. import models as M
from ..agent import repo
from ..engines import ladder
from ..engines import lesson as engine
from ..providers import chat
from ..world import TODAY
from . import progress, tutor

DONT_KNOW = ("पता नहीं", "नहीं पता", "नहीं आता", "मालूम नहीं", "pata nahi", "don't know", "dont know")


def begin(s: Session, child: M.Student, concept: str | None = None) -> dict | None:
    """A ladder on the given idea, or on the child's weakest one. None if there are no level questions for it."""
    saved = {r.concept_id: r.level for r in repo.levels(s, child.id) if r.concept_id in ladder.bank()}
    concept = concept if concept in ladder.bank() else None if concept else min(saved, key=saved.get, default="sci7.ch10.c2")
    if concept is None:
        return None
    rating = next((r["flag"] for r in progress.class_week(s, child.section_id, "sci")["students"] if r["id"] == child.id), None)
    return ladder.start(concept, ladder.start_level(saved.get(concept), rating))


def asked(state: dict) -> str:
    """The question as spoken. On the third try it comes with two choices."""
    item = ladder.item(state)
    if state["tries"] < 2:
        return item["q"]
    pair = [item["right"], item["wrong"]]
    if state["level"] % 2 == 0:
        pair.reverse()
    return f"इनमें से कौन सा सही है: {pair[0]}, या {pair[1]}?"


def _fold(text: str) -> str:
    return " ".join(re.sub(r"[.,!?।'\"“”-]", " ", text.lower().replace("़", "")).split())


def judge(item: dict, said: str) -> bool | None:
    """True or False, or None when it is not clear: nothing is marked then."""
    words, right, wrong = _fold(said), _fold(item["right"]), _fold(item["wrong"])
    if any(_fold(x) in words for x in DONT_KNOW):
        return False
    if words == right:
        return True
    if words == wrong:
        return False
    negated = re.search(r"(?<![ऀ-ॿ])(नहीं|नही|ना|not|nahi)(?![ऀ-ॿ])", words) and "नही" not in right
    hit = all(any(_fold(k) in words for k in group) for group in item["keys"])
    if hit and not negated and len(words.split()) <= len(right.split()) + 3 and not any(w in words for w in wrong.split() if len(w) > 3 and w not in right):
        return True
    rules = ("A child answers a school question aloud in Hindi. Compare with the correct answer. Reply with one word: "
             "yes (same idea, any wording), no (a wrong idea), or unsure (off topic, a question, or unclear). Never guess yes.")
    raw = chat.reply([{"role": "system", "content": rules},
                      {"role": "user", "content": f"Question: {item['q']}\nCorrect answer: {item['right']}\nChild said: {said[:300]}"}],
                     max_tokens=5, model=chat.BETTER, temperature=0)
    if raw is None:
        return hit and not negated or None
    verdict = raw.strip().lower()
    return True if verdict.startswith("yes") else False if verdict.startswith("no") else None


def turn(s: Session, child: M.Student, state: dict, said: str, picked: str | None, name: str) -> tuple[dict, list[str], str]:
    """(ladder state, what the teacher says, feedback kind)."""
    item = ladder.item(state)
    saved = tutor.saved_reply(said, name)
    if saved and saved[0] in ("unsafe", "sick"):
        if saved[0] == "unsafe":
            repo.note(s, child.id, "sci", "safety", state["concept"], said)
        return state, [saved[1]], "hint"
    if picked == "पता नहीं":
        verdict = False
    elif picked is not None:
        verdict = picked == item["right"]
    else:
        verdict = judge(item, said)
    if verdict is None:
        return state, [f"{name}, यह मैं पक्का समझ नहीं पाया। एक बार और अपने शब्दों में बताओ।"], "hint"
    level = state["level"]
    new, event = ladder.answer(state, verdict)
    outcome = None if event in ("hint", "choices") else {"up": "correct", "stay": "helped", "down": "not_yet"}[event]
    repo.practised(s, child.id, state["concept"], level, said, outcome, state["tries"] + 1, ladder.result(new))
    lines = {"up": [f"बिल्कुल सही {name}!" + ("" if new["done"] else " अब थोड़ा आगे का सवाल।")],
             "stay": [f"अब पकड़ लिया {name}, शाबाश!"],
             "hint": [f"कोई बात नहीं {name}। {item['hint']}"],
             "choices": [item["story"]],
             "down": [f"कोई बात नहीं {name}। सही बात है: {item['right']}।"] + ([] if new["done"] else ["एक आसान सवाल करते हैं।"])}[event]
    if new["done"]:
        lines.append("अभ्यास पूरा हुआ। अब आज का पाठ।")
    return new, lines, "good" if event in ("up", "stay") else "hint"


def slide(state: dict, greeting: list[str], pic: dict) -> dict:
    item = ladder.item(state)
    options = [item["right"], item["wrong"], "पता नहीं"]
    return {"id": "practice", "intro": [{"say": x, "pic": pic} for x in greeting], "say": asked(state), "pic": pic, "options": options}
