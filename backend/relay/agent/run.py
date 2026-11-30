"""One turn of conversation: decide what was meant, do it, and say what happened.

    screen -> turn() -> brain.decide() -> the role's own action -> saved data (repo) -> reply and screen action
"""
from sqlmodel import Session

from ..engines import lesson as engine
from ..engines.curriculum import Curriculum
from ..errors import missing
from ..services import assistant, classroom, lesson
from . import brain, repo

SORRY = "माफ़ कीजिए, अभी ठीक से समझ नहीं पाया। ज़रा दोबारा बोलिए।"
BYE = {"teacher": "ठीक है, ऐप बंद कर रहा हूँ।", "parent": "धन्यवाद जी। अपना ध्यान रखिए। नमस्ते!",
       "child": "ठीक है, आज की मेहनत सेव हो गई। फिर मिलेंगे!"}
CHILD_MEANS = {"answer": "answer", "explain": "explain", "doubt": "question", "ask": "ask", "other_subject": "switch",
               "progress": "progress", "resume": "resume", "chat": "chat"}


def turn(s: Session, cur: Curriculum, role: str, who: str, body: dict) -> dict:
    if role not in brain.ACTIONS:
        raise missing("Screen")
    return {"teacher": _teacher, "parent": _parent, "child": _child}[role](s, cur, who, body)


def _quiet(role: str, got: dict) -> dict | None:
    """Stop and close need nothing else."""
    if got["action"] == "stop":
        return {"action": "stop", "say": "", "by": got["by"]}
    if got["action"] in ("close", "end") and role != "child":
        return {"action": "close", "say": BYE[role], "by": got["by"]}
    return None


def _teacher(s, cur, teacher_id: str, body: dict) -> dict:
    said, context = body["said"], body["context"]
    if context.get("pick"):
        got = {"action": "show_child", "subject": "", "section": "", "name": "", "content": "", "by": "tap"}
    else:
        got = brain.decide("teacher", said, f"On screen: {context.get('view') or 'nothing'}, class {context.get('section') or '7B'}. "
                                            f"Relay just said: {body['last'] or 'nothing'}")
    quiet = _quiet("teacher", got)
    if quiet:
        return {**quiet, "view": None, "context": context}
    if got["action"] is None:
        return {"action": "show", "say": SORRY, "view": None, "context": context, "by": got["by"]}
    return {"action": "show", **classroom.act(s, cur, teacher_id, said, got, context), "by": got["by"]}


def _parent(s, cur, student_id: str, body: dict) -> dict:
    said = body["said"]
    got = brain.decide("parent", said, f"Relay just said: {body['last'] or 'asked if the parent has a question'}")
    quiet = _quiet("parent", got)
    if quiet:
        return quiet
    if got["action"] == "repeat" and body["last"]:
        return {"action": "show", "say": body["last"], "answer": body["last"], "beats": [{"say": body["last"], "focus": None}],
                "pic": None, "by": got["by"]}
    intent = got["action"] if got["action"] not in (None, "repeat") else "unknown"
    if intent in ("math", "overall") and got["subject"] == "math":
        intent = "math"
    return {"action": "show", **assistant.reply(s, cur, student_id, said, body["history"], intent), "by": got["by"]}


def _child(s, cur, student_id: str, body: dict) -> dict:
    said, subject = body["said"], body["subject"]
    shown = lesson.view(s, cur, student_id, subject)
    child = lesson._check(s, student_id, subject)
    row = lesson._row(s, student_id, subject)
    if row is None or row.state["done"]:
        got = brain.decide("child", said, "The lesson has not started or is over.")
        if got["action"] == "end":
            return {"action": "close", "say": BYE["child"], "by": got["by"]}
        return {"action": "stop", "say": "", "by": got["by"]}
    talk = row.state.get("talk") or {}
    waiting = talk.get("waiting")
    revise = talk.get("revise")
    step = engine.question(row.state)
    question = revise["say"] if revise else step["say"]
    options = [{"label": o, "keys": [o] if o != revise["right"] else revise["keys"]} for o in revise["options"]] if revise else step["opts"]
    # A short reply holding an answer's key word is marked at once against the answer key.
    if not waiting and not brain.control("child", said) and len(said.split()) <= 4 and engine.match(options, said):
        got = {"action": "answer", "option": 0, "by": "key"}
    else:
        choices = " ".join(f"{n}. {o['label']}" for n, o in enumerate(options, 1))
        state = "a doubt, or 'carry on' (the question is on hold)" if waiting else "an answer"
        got = brain.decide("child", said, f"Current question: {question} Choices: {choices}. Relay waits for: {state}.")
    action = got["action"]
    if action == "end":
        repo.end(s, student_id, subject)
        return {"action": "close", "say": BYE["child"], "by": got["by"]}
    if action == "stop":
        row.state = {**row.state, "talk": {**talk, "waiting": "ask"}}
        s.add(row)
        return {"action": "stop", "say": "", "by": got["by"]}
    if action == "repeat":
        return {"action": "repeat", "say": question, "lesson": shown, "by": got["by"]}
    if action is None and engine.match(options, said) is None:
        return {"action": "unclear", "say": SORRY, "by": got["by"]}
    view = lesson.answer(s, cur, student_id, subject, said, None, CHILD_MEANS.get(action, ""), got.get("option", 0))
    return {"action": "lesson", "say": "", "lesson": view, "child": child.name, "by": got["by"]}
