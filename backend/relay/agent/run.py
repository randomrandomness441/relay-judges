"""One turn of conversation: decide what was meant, do it, and say what happened.

    screen -> turn() -> brain.decide() -> the role's own action -> saved data (repo) -> reply and screen action
"""
from sqlmodel import Session

from ..engines import lesson as engine
from ..engines.curriculum import Curriculum
from ..errors import missing
from ..services import assistant, classroom, lesson, practice
from . import brain, repo, rules

SORRY = "माफ़ कीजिए, अभी ठीक से समझ नहीं पाया। ज़रा दोबारा बोलिए।"
BYE = {"teacher": "ठीक है, ऐप बंद कर रहा हूँ।", "parent": "धन्यवाद जी। अपना ध्यान रखिए। नमस्ते!",
       "child": "ठीक है, आज की मेहनत सेव हो गई। फिर मिलेंगे!"}
CHILD_MEANS = {"answer": "answer", "explain": "explain", "doubt": "question", "ask": "ask", "other_subject": "switch",
               "progress": "progress", "resume": "resume", "chat": "chat",
               "practice": "practice", "ask_teacher": "teacher"}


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
    if context.get("view") in ("homework", "message") and rules.refuses(said):
        return {"action": "show", "say": "ठीक है, नहीं भेजा।", "view": None, "context": {**context, "view": None, "draft": None}, "by": "rule"}
    blocked = rules.teacher_block(said, got["action"])
    if blocked:
        return {"action": "show", "say": blocked, "view": None, "context": context, "by": "rule"}
    outside = rules.no_data("teacher", said) if got["action"] not in ("save_note", "message_parent") else None
    if outside or got["action"] == "no_data":
        return {"action": "show", "say": outside or rules.NO_DATA, "view": None, "context": context, "by": "rule" if outside else got["by"]}
    if got["action"] is None:
        fallback = rules.without_ai("teacher", said)
        if fallback in (None, "show_class") and classroom.names_a_child(said):
            fallback = "show_child"
        if fallback == "message_parent":
            got["content"] = rules.message_content(said)
        if not fallback:
            return {"action": "show", "say": rules.cannot_understand(), "view": None, "context": context, "by": got["by"]}
        got["action"] = fallback
    return {"action": "show", **classroom.act(s, cur, teacher_id, said, got, context), "by": got["by"]}


def _line(text: str, by: str) -> dict:
    return {"action": "show", "say": text, "answer": text, "beats": [{"say": text, "focus": None}], "pic": None, "by": by}


def _parent(s, cur, student_id: str, body: dict) -> dict:
    said = body["said"]
    rule = rules.parent(said)
    if rule:
        if rule[0] == "end":
            return {"action": "close", "say": BYE["parent"], "by": "rule"}
        return _line(rule[1], "rule")
    outside = None if rules.tell_teacher(said) else rules.no_data("parent", said)
    if outside:
        return _line(outside, "rule")
    got = brain.decide("parent", said, f"Relay just said: {body['last'] or 'asked if the parent has a question'}")
    quiet = _quiet("parent", got)
    if quiet:
        if quiet["action"] == "close" and rules.nodding(said):  # "अच्छा" is listening, not leaving
            return _line("जी। और कुछ पूछना है?", "rule")
        return quiet
    if got["action"] == "repeat" and body["last"]:
        return _line(body["last"], got["by"])
    intent = got["action"] if got["action"] not in (None, "repeat") else None
    if rules.tell_teacher(said):
        intent = "tell_teacher"
    intent = intent or rules.without_ai("parent", said)
    if intent == "no_data":
        return _line(rules.NO_DATA + rules.ASK_SCHOOL, got["by"])
    if intent is None:
        return _line(rules.cannot_understand() if got["action"] is None else assistant.UNKNOWN, got["by"])
    if intent in ("math", "overall") and got["subject"] == "math":
        intent = "math"
    # "How is my child doing in studies?" is about both subjects, even right after talking about one.
    if intent in ("math", "science") and assistant.general_question(said):
        intent = "overall"
    return {"action": "show", **assistant.reply(s, cur, student_id, said, body["history"], intent), "by": got["by"]}


def _child(s, cur, student_id: str, body: dict) -> dict:
    said, subject = body["said"], body["subject"]
    child = lesson._check(s, student_id, subject)
    name, girl = lesson._called(child), child.gender.lower().startswith("f")
    rule = rules.child(said, name, girl)
    if rule:
        if rule[0] in rules.SERIOUS:
            repo.note(s, student_id, subject, "safety", "", said)
        return {"action": "unsafe", "say": rule[1], "by": "rule"}
    shown = lesson.view(s, cur, student_id, subject)
    row = lesson._row(s, student_id, subject)
    if row is None or row.state["done"]:
        got = brain.decide("child", said, "The lesson has not started or is over.")
        if got["action"] == "unsafe":
            repo.note(s, student_id, subject, "safety", "", said)
            return {"action": "unsafe", "say": rules.worry(name), "by": got["by"]}
        if got["action"] == "end":
            return {"action": "close", "say": BYE["child"], "by": got["by"]}
        return {"action": "stop", "say": "", "by": got["by"]}
    talk = row.state.get("talk") or {}
    waiting = talk.get("waiting")
    revise = talk.get("revise")
    step = engine.question(row.state)
    question = revise["say"] if revise else step["say"]
    options = [{"label": o, "keys": [o] if o != revise["right"] else revise["keys"]} for o in revise["options"]] if revise else step["opts"]
    if talk.get("practice"):  # level questions are judged in practice.py, not by key words here
        question, options = practice.asked(talk["practice"]), []
    # A short reply holding an answer's key word is marked at once against the answer key.
    if options and not waiting and not brain.control("child", said) and len(said.split()) <= 4 and engine.match(options, said) \
            and rules.plain_answer(said, options):
        got = {"action": "answer", "option": 0, "by": "key"}
    else:
        choices = " ".join(f"{n}. {o['label']}" for n, o in enumerate(options, 1))
        state = "a doubt, or 'carry on' (the question is on hold)" if waiting else "an answer"
        got = brain.decide("child", said, f"Current question: {question} Choices: {choices}. Relay waits for: {state}.")
    action = got["action"]
    if action == "unsafe":
        repo.note(s, student_id, subject, "safety", step["id"], said)
        return {"action": "unsafe", "say": rules.worry(name), "by": got["by"]}
    if got["by"] == "ai" and (action == "end" and not rules.asks_to_leave(said) or action == "stop" and not rules.asks_to_pause(said)):
        action = "chat"  # rude or unclear talk never closes a child's lesson
    if action == "answer" and rules.asking(said):
        action = "doubt"  # a question is never marked as an answer
    if action == "end":
        repo.end(s, student_id, subject)
        return {"action": "close", "say": BYE["child"], "by": got["by"]}
    if action == "stop":
        row.state = {**row.state, "talk": {**talk, "waiting": "ask"}}
        s.add(row)
        return {"action": "stop", "say": "", "by": got["by"]}
    if action == "repeat":
        return {"action": "repeat", "say": question, "lesson": shown, "by": got["by"]}
    if action is None:
        action = rules.without_ai("child", said)  # basic commands with no AI
    if action is None and not (options and engine.match(options, said)):
        return {"action": "unclear", "say": rules.cannot_understand(SORRY), "by": got["by"]}
    view = lesson.answer(s, cur, student_id, subject, said, None, CHILD_MEANS.get(action, ""))
    return {"action": "lesson", "say": "", "lesson": view, "child": child.name, "by": got["by"]}
