"""Saved lessons, and what the parent and teacher hear about them. Only saved facts, nothing guessed."""
import copy
import random
import re

from sqlmodel import Session, select

from .. import models as M
from ..agent import repo, rules
from ..engines import lesson as engine
from ..engines.curriculum import Curriculum
from ..errors import conflict, missing
from ..providers import chat
from ..world import TODAY
from . import common, history, practice, report_app, student, tutor

TEACHERS = {"sci": "sharma", "math": "verma"}


def _check(s: Session, student_id: str, subject: str = "sci") -> M.Student:
    if subject not in engine.lessons():
        raise missing("Lesson")
    child = student.profile(s, student_id)
    _table(s)
    return child


def _table(s: Session) -> None:
    """Sandboxes copied before this table existed get it here."""
    M.LessonRun.__table__.create(s.connection(), checkfirst=True)


def _rows(s, student_id) -> list[M.LessonRun]:
    rows = s.exec(select(M.LessonRun).where(M.LessonRun.student_id == student_id,
                                            M.LessonRun.date == TODAY.isoformat()).order_by(M.LessonRun.id)).all()
    return [r for r in rows if r.state.get("v") == engine.VERSION]


def _row(s, student_id, subject) -> M.LessonRun | None:
    return next((r for r in _rows(s, student_id) if r.subject == subject), None)


def _taught(s: Session, cur: Curriculum, section_id: str, subject: str = "sci") -> list[str]:
    """What this subject's teacher recorded today: plain Hindi for science, section names for maths."""
    log = common.log_on(s, f"{TEACHERS[subject]}-{section_id}")
    if not log or log.status != "confirmed":
        return []
    if subject == "math":
        return [common.section_view(cur, x)["short"] for x in log.sections_covered]
    return [report_app._fact(c, "reveal")["text"] for c in cur.concepts_for(log.sections_covered) if c in cur.bank]


def _called(child: M.Student) -> str:
    first = child.name.split()[0]
    return {"Riya": "रिया", "Aman": "अमन", "Pooja": "पूजा"}.get(first, first)


def _spoken(base: dict, child: M.Student, state: dict) -> dict:
    """Turn the lesson into one teacher talking to this child."""
    talk = state.get("talk")
    if not talk:
        return base
    name = _called(child)
    if base["slide"] and talk.get("practice"):
        base["slide"] = practice.slide(talk["practice"], talk["greeting"], engine.question(state)["pic"])
        return base
    if base["slide"] and talk.get("revise"):
        item = talk["revise"]
        pic = engine.question(state)["pic"]
        base["slide"] = {"id": "revise", "intro": [{"say": x, "pic": pic} for x in talk["greeting"]], "say": item["say"],
                         "pic": pic, "options": item["options"]}
        return base
    if base["feedback"]:
        base["feedback"] = tutor.bridge(base["feedback"], state["turn"], name, talk.get("said", ""))
    if base["slide"] and talk.get("greeting") and not state["results"]:
        pic = base["slide"]["pic"]
        base["slide"] = {**base["slide"], "intro": [*({"say": x, "pic": pic} for x in talk["greeting"]), *base["slide"]["intro"]]}
    if base["slide"] and talk.get("moved"):
        base["slide"] = {**base["slide"], "intro": [{"say": tutor.next_line(state["turn"], name), "pic": base["slide"]["pic"]},
                                                    *base["slide"]["intro"]]}
    return base


def _show(child: M.Student, subject: str, state: dict | None) -> dict:
    lesson = engine.content(subject)
    base = {"name": child.name.split()[0], "subject": subject, "topic": lesson["topic"], "started": state is not None}
    state = state or engine.start(subject)
    q = engine.question(state)
    ids = [x["id"] for x in lesson["steps"]]
    shown = {**base, "turn": state["turn"], "done": state["done"], "stopped": state["stopped"],
            "learnt": engine.learnt(state), "recalled": state["results"].get("recall", {}).get("ok"),
            "dots": ["on" if state["results"].get(i, {}).get("ok") else "now" if i == state["step"] else "" for i in ids],
            "slide": None if state["done"] else {"id": q["id"], "intro": q["intro"] if state["tries"] == 0 else [],
                                                 "say": q["say"], "pic": q["pic"],
                                                 "options": [o["label"] for o in q["opts"]]},
            "feedback": state["feedback"], "trail": state["trail"]}
    return _spoken(shown, child, state)


def view(s: Session, cur: Curriculum, student_id: str, subject: str) -> dict:
    child = _check(s, student_id, subject)
    row = _row(s, student_id, subject)
    shown = _show(child, subject, row.state if row else None)
    state = row.state if row else None
    if state and state.get("talk") and not (state["talk"].get("revise") or state["talk"].get("practice")) \
            and state["results"] and shown["slide"]:
        # Coming back: say where we were before asking again.
        line = f"{_called(child)}, अच्छा हुआ तुम लौट आए। हम “{engine.question(state)['idea']}” पर थे। वहीं से आगे चलते हैं।"
        if child.gender.lower().startswith("f"):
            line = line.replace("लौट आए", "लौट आईं")
        shown["slide"] = {**shown["slide"], "intro": [{"say": line, "pic": shown["slide"]["pic"]}]}
    return {**shown,
            "taught_today": bool(_taught(s, cur, child.section_id, subject))}


def start(s: Session, cur: Curriculum, student_id: str, subject: str, greet: bool = False, second: bool = False) -> dict:
    """Begin today's lesson, or begin it again. With `greet`, the teacher greets and revises first."""
    child = _check(s, student_id, subject)
    row = _row(s, student_id, subject) or M.LessonRun(student_id=student_id, date=TODAY.isoformat(), subject=subject)
    state = engine.start(subject)
    if greet:
        sent = s.exec(select(M.LessonRun).where(M.LessonRun.student_id == student_id, M.LessonRun.date == TODAY.isoformat(),
                                                M.LessonRun.subject == f"hw:{subject}")).first()
        greeting = tutor.greeting(_called(child), child.gender.lower().startswith("f"), subject,
                                  {k: engine.content(k)["topic"] for k in TEACHERS}, second)
        if sent:  # practice the teacher prepared is asked first
            greeting.append("तुम्हारी टीचर ने तुम्हारे लिए एक सवाल भेजा है। पहले वही करते हैं।")
        ladder = practice.begin(s, child, sent.state["concept"]) if sent and sent.state.get("concept") else None
        state["talk"] = {"revise": tutor.from_teacher(sent.state) if sent and not ladder else None, "practice": ladder,
                         "greeting": greeting}
    repo.restart(s, student_id, subject)
    row.state = state  # assigned once, complete: a query in between would otherwise save it half built
    s.add(row)
    return _show(child, subject, row.state)


def recall(s: Session, cur: Curriculum, student_id: str, subject: str) -> dict:
    """Stands in for the next day, since the demo clock stays on one date."""
    child = _check(s, student_id, subject)
    row = _row(s, student_id, subject)
    if row is None or not row.state["done"] or "recall" in row.state["results"]:
        raise conflict("Finish the lesson first.")
    row.state = engine.start_recall(row.state)
    s.add(row)
    return _show(child, subject, row.state)


def answer(s: Session, cur: Curriculum, student_id: str, subject: str, said: str | None, option: int | None,
           meant: str = "") -> dict:
    """`meant` is the agent's reading of the words ("answer", "explain", "question", "ask", "switch", "progress",
    "resume", "practice", "teacher", "chat"). It never decides whether an answer is right."""
    child = _check(s, student_id, subject)
    row = _row(s, student_id, subject)
    if row is None or row.state["done"]:
        raise conflict("Start the lesson first.")
    talk = row.state.get("talk")
    before_state = copy.deepcopy(row.state)
    if talk is not None and option is None and said and said.strip():
        aside = _doubt(s, cur, child, subject, row, said.strip(), meant)
        if aside is not None:
            return aside
        talk = row.state["talk"]
    if talk and talk.get("practice"):
        return _practise(s, child, subject, row, said, option)
    if talk and talk.get("revise"):
        return _revise(s, child, subject, row, said, option)
    step = engine.question(row.state)
    options = step["opts"]
    before = row.state["step"]
    if option is not None and option < len(options):
        words = options[option]["label"]
        row.state = engine.answer(row.state, options[option])
    elif said and said.strip():
        words = said.strip()
        heard = tutor.hide(words, (child.name.split()[0], _called(child)))
        aside = talk is not None and tutor.saved_reply(words, "")
        found = engine.match(options, said) if rules.plain_answer(said, options) else None
        if found is None and not aside and meant in ("", "answer") and not rules.asking(said):
            found = _meant(step["say"], options, heard)  # a strict second reading: unsure marks nothing
        saved = tutor.saved_reply(words, _called(child)) if talk is not None else None
        if saved and saved[0] == "unsafe":
            found = None  # never mark a child's distress as an answer
            repo.note(s, student_id, subject, "safety", step["id"], words)
        stuck = talk.get("unclear", 0) + 1 if talk is not None and found is None and not saved else 0
        row.state = engine.skip(row.state, words) if stuck >= 3 else engine.answer(row.state, found, words)
        if talk is not None:
            row.state = {**row.state, "talk": {**row.state["talk"], "unclear": stuck % 3}}
        if stuck >= 3:
            pass  # explained and moved on, so a question never repeats for ever
        elif saved and found is None:
            row.state["feedback"] = {"kind": "hint", "chat": True, "frames": [{"say": saved[1], "pic": step["pic"]}]}
        elif found is None and talk is not None:
            right = [k for o in options if o["ok"] for k in (o["label"], *o["keys"]) if len(k) > 2]
            line = tutor.side_talk(words, step["say"], engine.content(subject)["topic"],
                                   s.get(M.ClassSection, child.section_id).grade, child.gender.lower().startswith("f"),
                                   (child.name.split()[0], _called(child)), right)
            if line:
                row.state["feedback"] = {"kind": "hint", "chat": True, "frames": [{"say": line, "pic": step["pic"]}]}
    else:
        raise conflict("Say or choose an answer.")
    if talk is not None:
        row.state = {**row.state, "talk": {**row.state["talk"], "said": words, "moved": row.state["step"] != before,
                                           "greeting": [], "waiting": None}}
    repo.record(s, student_id, subject, before_state, row.state, words)
    s.add(row)
    return _show(child, subject, row.state)


MORE_DOUBT = "समझ आया? कोई और सवाल हो तो पूछो, नहीं तो “चलो” बोलो।"


def _doubt(s: Session, cur: Curriculum, child: M.Student, subject: str, row: M.LessonRun, words: str, meant: str) -> dict | None:
    """A child's own question in the middle of the lesson. The lesson keeps its place and comes back to the same question.

    None means the words are for the lesson itself (an answer, or talk handled there).
    """
    talk, name = row.state["talk"], _called(child)
    step = engine.question(row.state)
    revise = talk.get("revise")
    if talk.get("practice"):
        item = practice.ladder.item(talk["practice"])
        revise = {"right": item["right"], "story": item["story"]}
    saved = tutor.saved_reply(words, name)
    if saved and saved[0] in ("unsafe", "sick", "answer"):
        return None  # fixed safe replies come first
    waiting = talk.get("waiting")
    if meant in ("", "answer") or (meant == "chat" and not waiting):
        return None
    girl = child.gender.lower().startswith("f")
    subjects = {"sci": "विज्ञान", "math": "गणित"}
    hold, now = True, "ask"
    if meant == "resume":
        hold, now = False, None
        lines = [f"बढ़िया {name}। चलो, वहीं से आगे चलते हैं।"]
        why = "No more doubts: back to the same question."
    elif meant == "practice":
        ladder = practice.begin(s, child) if subject == "sci" else None
        talk = {**talk, "practice": ladder or talk.get("practice")}
        hold, now = False, None
        lines = ([f"ज़रूर {name}, थोड़ा अभ्यास करते हैं।"] if ladder else
                 [f"{name}, अभी अलग अभ्यास सिर्फ़ विज्ञान में है। चलो, आज का सवाल करते हैं।"])
        why = "Asked for practice: start the level ladder."
    elif meant == "teacher":
        repo.send(s, child.id, "child", "teacher", "question", words)
        lines = [f"ठीक है {name}, तुम्हारी बात टीचर के लिए सेव कर दी है। कुछ और पूछना हो तो पूछो, नहीं तो “चलो” बोलो।"]
        why = "Wants the teacher: save the message."
    elif meant == "ask":
        lines = [f"हाँ {name}, ज़रूर पूछो। मैं सुन रहा हूँ।"]
        why = "Wants to ask: listen."
    elif meant == "switch":
        other = subjects["math" if subject == "sci" else "sci"]
        now = "offered"
        lines = [f"{other} भी ज़रूर पढ़ेंगे {name}। पहले {subjects[subject]} का यह हिस्सा पूरा कर लें, ताकि कुछ छूटे नहीं।",
                 f"अभी {other} का कोई सवाल मन में हो, तो पूछ लो, नहीं तो “चलो” बोलो।"]
        why = "Asked for the other subject: finish this part first, but take a question."
    elif meant == "progress":
        from . import insight  # imported here because it reads lessons from this module

        known = insight.collect(s, cur, child.id)
        key = "math" if any(x in words.lower() for x in ("गणित", "मैथ", "math")) else \
            "sci" if any(x in words.lower() for x in ("विज्ञान", "साइंस", "science")) else subject
        card = known["cards"][key]
        doing = "आगे बढ़ रही हो" if girl else "आगे बढ़ रहे हो"
        first = (f"{name}, {card['name']} में तुम लगातार {doing}, शाबाश!" if known["directions"][key] == "up"
                 else f"{name}, {card['name']} में तुम अच्छी कोशिश कर {'रही' if girl else 'रहे'} हो।")
        lines = [first, *([f"तुम्हें यह अच्छे से आता है: {card['good'][0]}।"] if card["good"] else []),
                 f"“{card['topic']}” हम साथ में पक्का करेंगे। कोई और सवाल हो तो पूछो, नहीं तो “चलो” बोलो।"]
        why = "Asked how they are doing: encourage from saved progress."
    else:  # explain, question, or more talk while we are listening
        example = revise.get("story") if revise else step.get("example")
        line = None
        # "Explain this" about the question on screen gets the written example the first time; other questions go to the model.
        if meant != "explain" or not example or talk.get("explained") == step["id"]:
            right = revise["right"] if revise else next(o["label"] for o in step["opts"] if o["ok"])
            line = tutor.explain(words, engine.content(subject)["topic"],
                                 s.get(M.ClassSection, child.section_id).grade, girl, (child.name.split()[0], name), right)
        used = line is None and bool(example)
        if line is None and not example:  # nothing reliable to say: the teacher gets the question
            repo.send(s, child.id, "child", "teacher", "question", words)
        line = line or example or "यह मुझे पक्का नहीं पता। तुम्हारा सवाल टीचर के लिए सेव कर दिया है।"
        lines = [f"अच्छा सवाल {name}।" if meant == "question" else f"कोई बात नहीं {name}, आसान तरीके से समझते हैं।", line, MORE_DOUBT]
        if used:
            talk = {**talk, "explained": step["id"]}
        why = "Doubt: explained with an example, then asked if there is another."
    state = {**row.state, "turn": row.state["turn"] + 1,
             "talk": {**talk, "waiting": now, "said": "", "moved": False, "greeting": []},
             "feedback": None,
             "trail": [*row.state["trail"], {"kind": "x", "idea": step["idea"], "said": words, "why": why}]}
    row.state = state
    if meant in ("explain", "question"):
        repo.note(s, child.id, subject, "doubt", step["id"], words)
    s.add(row)
    shown = _show(child, subject, state)
    if shown["slide"]:
        shown["slide"] = {**shown["slide"], "intro": []}
    pic = step["pic"]
    return {**shown, "hold": hold, "feedback": {"kind": "hint", "chat": True, "frames": [{"say": x, "pic": pic} for x in lines]}}


def _practise(s: Session, child: M.Student, subject: str, row: M.LessonRun, said: str | None, option: int | None) -> dict:
    """One answer on the level ladder. When it is finished the lesson carries on."""
    ladder = row.state["talk"]["practice"]
    options = practice.slide(ladder, [], {})["options"]
    picked = options[option] if option is not None and 0 <= option < len(options) else None
    words = picked or (said or "").strip()
    if not words:
        raise conflict("Say or choose an answer.")
    new, lines, kind = practice.turn(s, child, ladder, words, picked, _called(child))
    pic = engine.question(row.state)["pic"]
    talk = {**row.state["talk"], "practice": None if new["done"] else new, "greeting": [], "said": "", "moved": False, "waiting": None}
    row.state = {**row.state, "turn": row.state["turn"] + 1, "talk": talk,
                 "trail": [*row.state["trail"], {"kind": "ok" if kind == "good" else "x", "idea": f"अभ्यास स्तर {ladder['level']}",
                                                 "said": words, "why": "Level practice: the ladder picks the next question."}]}
    s.add(row)
    shown = _show(child, subject, row.state)
    return {**shown, "feedback": {"kind": kind, "frames": [{"say": x, "pic": pic} for x in lines]}}


def _revise(s: Session, child: M.Student, subject: str, row: M.LessonRun, said: str | None, option: int | None) -> dict:
    """The warm-up question from earlier days. It is never marked against the child's lesson."""
    item = row.state["talk"]["revise"]
    words = item["options"][option] if option is not None and option < len(item["options"]) else (said or "").strip()
    if not words:
        raise conflict("Say or choose an answer.")
    ok, line = tutor.revision_reply(item, words, _called(child))
    pic = engine.question(row.state)["pic"]
    row.state = {**row.state, "turn": row.state["turn"] + 1, "talk": {"greeting": [], "said": "", "moved": False, "revise": None},
                 "trail": [*row.state["trail"], {"kind": "ok" if ok else "x", "idea": f"दोहराई: {item['idea']}", "said": words,
                                                 "why": "Revision from earlier days. Remind, then start today's lesson."}]}
    s.add(row)
    shown = _show(child, subject, row.state)
    return {**shown, "feedback": {"kind": "good" if ok else "hint", "frames": [{"say": line, "pic": pic}]}}


def _meant(question: str, options: list[dict], said: str) -> dict | None:
    """Words that match no keyword: ask Sarvam which choice the child meant. Unsure means no choice, nothing marked."""
    if not chat.available():
        return None
    choices = "\n".join(f"{n}. {o['label']}" for n, o in enumerate(options, 1))
    rules = ("A child answers a lesson question aloud in Hindi. Reply with only the number of the choice the child clearly "
             "means. Reply 0 if the words are off the topic, unclear, or could mean more than one choice. A different thing, such as "
             "another gas, number or part, is never the same as a choice. Never guess.")
    raw = chat.reply([{"role": "system", "content": rules},
                      {"role": "user", "content": f"Question: {question}\n{choices}\nChild said: {said[:300]}"}], max_tokens=5,
                     model=chat.BETTER, temperature=0)
    found = re.match(r"\s*(\d)", raw or "")
    number = int(found.group(1)) if found else 0
    return options[number - 1] if 1 <= number <= len(options) else None


# ---- the parent's call ----
def _chart(title: str, items: list[dict]) -> dict:
    return {"kind": "ideas", "title": title, "items": [{"label": i["label"], "mark": i["mark"]} for i in items]}


def parent_report(s: Session, cur: Curriculum, student_id: str) -> dict:
    child = _check(s, student_id)
    name = _called(child)
    played = [r for r in _rows(s, student_id) if r.state["results"]]
    row = played[-1] if played else None
    taught = {k: _taught(s, cur, child.section_id, k) for k in TEACHERS}
    subject = row.subject if row else "math" if taught["math"] and not taught["sci"] else "sci"
    lesson = engine.content(subject)
    state = row.state if row else None
    # Why we are calling comes first, in one breath, and then the parent may ask anything.
    done = [r for r in _rows(s, student_id) if r.subject in TEACHERS and r.state["done"]]
    if len(done) == len(TEACHERS):
        reason = f"{name} ने आज का विज्ञान और गणित का होमवर्क पूरा कर लिया है। उसे शाबाशी ज़रूर दीजिए।"
    else:
        reason = f"आज {name} का विज्ञान और गणित का होमवर्क तैयार है। लगभग 30 से 40 मिनट लगेंगे।"

    answers = {
        "hello": {"pic": None, "say": f"नमस्ते जी! मैं रिले बोल रहा हूँ, {name} के स्कूल से। {reason} कुछ पूछना हो तो पूछिए।"},
        "more": {"pic": None, "say": "जी, बताइए: पढ़ाई, दिक्कत, मदद, हफ्ता, या कितनी देर?"},
        "bye": {"pic": None, "say": "धन्यवाद जी। अपना ध्यान रखिए। नमस्ते!"},
    }

    from . import answers as teacher, insight  # imported here because they read lessons from this module

    known = insight.collect(s, cur, student_id)
    for topic, intent in (("progress", "overall"), ("today", "homework_done"), ("week", "regular"), ("help", "help"),
                          ("time", "time"), ("hard", "weak")):
        got = teacher.answer(intent, known, first_turn=False)
        answers[topic] = {"pic": got["pic"], "say": " ".join(b["say"] for b in got["beats"]), "beats": got["beats"]}
    # Each answer ends with a yes-or-no question, so the parent always knows what to say next.
    for topic in ("progress", "today", "hard", "help", "time", "week"):
        answers[topic] = {**answers[topic], "say": f"{answers[topic]['say']} और कुछ जानना है?",
                          "beats": answers[topic]["beats"] + [{"say": "और कुछ जानना है?", "focus": None}]}
    return {"name": name, "answers": answers}


# ---- what the teacher sees ----
def _recorded_days(s: Session, assignment_id: str) -> tuple[int, bool]:
    """(school days recorded among the last six, whether today is one of them)"""
    done = {log.date for log in common.logs(s, assignment_id) if log.status != "draft"}
    day, recent = TODAY, []
    for _ in range(6):
        recent.append(day.isoformat())
        day = common.previous_school_day(day)
    return sum(d in done for d in recent), TODAY.isoformat() in done


def class_summary(s: Session, cur: Curriculum, section_id: str, subject: str) -> dict:
    if subject not in engine.lessons():
        raise missing("Lesson")
    _table(s)
    students = common.roster(s, section_id)
    rows = []
    for child in students:
        row = _row(s, child.id, subject)
        if row and row.state["results"]:
            rows.append((child, row.state))
    states = [x for _, x in rows]
    ideas = []
    for step in engine.content(subject)["steps"]:
        if step["id"] in ("check", "new"):
            continue
        stuck = [x["results"][step["id"]] for x in states
                 if step["id"] in x["results"] and not x["results"][step["id"]]["first"]]
        if stuck:
            ideas.append({"idea": step["idea"], "stuck": len(stuck), "fixed": sum(r["ok"] for r in stuck),
                          "tip": step["teacher_tip"]})
    ideas.sort(key=lambda i: (i["fixed"] - i["stuck"], -i["stuck"]))
    tested = [x for x in states if "new" in x["results"]]
    children = [{"id": c.id, "name": c.name.split()[0], "roll": c.roll,
                 "mark": "help" if x["stopped"] or (x["done"] and not engine.learnt(x)) else
                         "good" if x["done"] else "doing"} for c, x in rows]
    children.sort(key=lambda c: (("help", "doing", "good").index(c["mark"]), c["roll"]))
    recorded, today = _recorded_days(s, f"{TEACHERS[subject]}-{section_id}")
    return {"section": section_id, "subject": subject, "topic": engine.content(subject)["topic"],
            "total": len(students), "started": len(states), "finished": sum(x["done"] for x in states),
            "before": sum(x["results"].get("check", {}).get("ok", False) for x in tested),
            "after": sum(engine.learnt(x) for x in tested), "tested": len(tested),
            "ideas": ideas, "children": children, "sample": any(x.get("sample") for x in states),
            "recorded_days": recorded, "recorded_today": today}


def student_report(s: Session, cur: Curriculum, student_id: str, subject: str) -> dict:
    """One child, for the teacher."""
    child = _check(s, student_id, subject)
    row = _row(s, student_id, subject)
    state = row.state if row and row.state["results"] else None
    hard = engine.needed_help(state) if state else []
    lesson = engine.content(subject)
    base = student.today(s, cur, student_id)
    return {"name": child.name, "roll": child.roll, "topic": lesson["topic"],
            "sample": bool(state and state.get("sample")), "finished": bool(state and state["done"]),
            "chart": _chart(lesson["subject"], engine.progress(state, subject)),
            "before": state["results"].get("check", {}).get("ok") if state else None,
            "after": state["results"].get("new", {}).get("ok") if state else None,
            "recall": state["results"].get("recall", {}).get("ok") if state else None,
            "said": [{"idea": t["idea"], "said": t["said"], "ok": t["kind"] == "ok"} for t in state["trail"]] if state else [],
            "days": sum(d["done"] or (d["today"] and any(r.state["done"] for r in _rows(s, student_id)))
                        for d in base["week"]), "of": len(base["week"]),
            "tip": engine.step_by_id(hard[0], subject)["teacher_tip"] if hard else None}


def sample_class(s: Session, cur: Curriculum, section_id: str, subject: str) -> dict:
    """Made-up lessons for classmates, so the teacher screen can be shown. Always labelled as sample."""
    if subject not in engine.lessons():
        raise missing("Lesson")
    _table(s)
    rng = random.Random(7)
    for child in common.roster(s, section_id)[:24]:
        if child.id == "riya" or _row(s, child.id, subject):
            continue
        state, skill, steps = engine.start(subject), min(0.9, max(0.25, child.ability + rng.uniform(-0.15, 0.1))), rng.randint(3, 30)
        while not state["done"] and steps:
            options = engine.question(state)["opts"]
            right = rng.random() < (0.2 if state["step"] == "check" else skill)
            state = engine.answer(state, next(o for o in options if o["ok"] == right))
            steps -= 1
        state["sample"] = True
        s.add(M.LessonRun(student_id=child.id, date=TODAY.isoformat(), subject=subject, state=state))
    s.flush()
    return class_summary(s, cur, section_id, subject)
