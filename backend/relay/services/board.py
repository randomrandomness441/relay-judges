"""What the button menus show: a child's progress, a class's progress, and the teacher's lesson notes.

One simple measure: every idea has a level from 0 to 4.
    score of an idea        level x 25 (out of 100)
    score of a chapter      average of its ideas
    overall                 average of the chapters
    strong                  level 3 or 4      to revise: level 0 or 1      in between: getting there
"""
from sqlmodel import Session, select

from .. import models as M
from ..engines import ladder
from ..engines.curriculum import Curriculum
from ..errors import missing
from ..providers import llm
from ..world import TODAY
from . import classroom, common, history, lesson, practice, teacher as notes

SUBJECTS = {"sci": ("विज्ञान", "अध्याय 10: पौधों में जीवन"), "math": ("गणित", "अध्याय 8: भिन्न")}


def _avg(values: list[int]) -> int | None:
    return round(sum(values) / len(values)) if values else None


def _mark(score: int) -> str:
    return "strong" if score >= 75 else "weak" if score < 50 else "ok"


def child(s: Session, cur: Curriculum, student_id: str) -> dict:
    who = lesson._check(s, student_id)
    subjects, past = [], []
    for key, (name, chapter) in SUBJECTS.items():
        ideas = [{"id": i.get("id"), "text": i["text"], "score": i["level"] * 25, "mark": _mark(i["level"] * 25),
                  "practice": i.get("id") in ladder.bank()} for i in history.ideas(s, who, key)]
        subjects.append({"key": key, "name": name, "chapter": chapter, "score": _avg([i["score"] for i in ideas]), "ideas": ideas})
        past += [{"date": d["date"], "day": d["day"], "subject": name, "topic": d["topic"], "score": d["score"]}
                 for d in history.days(s, who, key)]
    return {"name": who.name, "overall": _avg([x["score"] for x in subjects if x["score"] is not None]), "subjects": subjects,
            "past": sorted(past, key=lambda d: d["date"], reverse=True)}


def classroom_view(s: Session, cur: Curriculum, section: str) -> dict:
    roster = common.roster(s, section)
    if not roster:
        raise missing("Class")
    subjects = []
    for key, (name, chapter) in SUBJECTS.items():
        topics: dict[str, list[int]] = {}
        students = []
        for who in roster:
            ideas = history.ideas(s, who, key)
            for i in ideas:
                topics.setdefault(i["text"], []).append(i["level"] * 25)
            weakest = min(ideas, key=lambda i: i["level"], default=None)
            students.append({"id": who.id, "name": who.name, "score": _avg([i["level"] * 25 for i in ideas]),
                             "revise": weakest["text"] if weakest and weakest["level"] < 2 else None,
                             "ideas": [{"text": i["text"], "score": i["level"] * 25, "mark": _mark(i["level"] * 25)} for i in ideas]})
        rows = [{"text": t, "score": _avg(v), "mark": _mark(_avg(v)), "weak": sum(x < 50 for x in v)} for t, v in topics.items()]
        subjects.append({"key": key, "name": name, "chapter": chapter, "score": _avg([r["score"] for r in rows]),
                         "topics": sorted(rows, key=lambda r: r["score"]),
                         "students": sorted(students, key=lambda x: x["score"] if x["score"] is not None else 101)})
    return {"section": section, "subjects": subjects}


def lesson_notes(s: Session, cur: Curriculum, teacher_id: str, section: str) -> dict:
    a = common.assignment(s, teacher_id, section)
    rows = s.exec(select(M.TeachingLog).where(M.TeachingLog.assignment_id == a.id).order_by(M.TeachingLog.date.desc())).all()
    return {"section": section, "notes": [
        {"id": r.id, "date": r.date, "today": r.date == TODAY.isoformat(), "text": r.raw_transcript,
         "lessons": [f"{v['number']} {v['short']}" for v in (common.section_view(cur, x) for x in r.sections_covered)]}
        for r in rows if r.raw_transcript or r.sections_covered]}


def save_note(s: Session, cur: Curriculum, teacher_id: str, section: str, text: str, note_id: int | None) -> dict:
    """A typed or dictated note. With `note_id` it replaces that note's words."""
    a = common.assignment(s, teacher_id, section)
    if note_id is None:
        say, view = classroom._save_note(s, cur, teacher_id, section, text, free=True)
        return {"saved": view["type"] == "saved", "say": say}
    row = s.get(M.TeachingLog, note_id)
    if row is None or row.assignment_id != a.id:
        raise missing("Note")
    parsed = llm.parse_log(cur, text, a.subject_id, section, notes.profile(s, teacher_id))
    row.raw_transcript = text.strip()
    if parsed["sections_covered"]:
        row.sections_covered, row.pages = parsed["sections_covered"], parsed["pages"]
    s.add(row)
    return {"saved": True, "say": "नोट बदल दिया।"}


def start_practice(s: Session, cur: Curriculum, student_id: str, concept: str) -> dict:
    """Practise one idea chosen from the progress screen, then carry on with the lesson."""
    who = lesson._check(s, student_id, "sci")
    state = practice.begin(s, who, concept)
    if state is None:
        raise missing("Practice")
    lesson.start(s, cur, student_id, "sci", greet=True)
    s.flush()
    row = lesson._row(s, student_id, "sci")
    greeting = [f"{lesson._called(who)}, इस बात का थोड़ा अभ्यास करते हैं।"]
    row.state = {**row.state, "talk": {"greeting": greeting, "revise": None, "practice": state}}
    s.add(row)
    return lesson._show(who, "sci", row.state)
