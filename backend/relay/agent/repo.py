"""Everything the agent saves and reads. The AI never writes numbers: they are counted here from saved answers."""
from sqlmodel import Session, select

from .. import models as M
from ..engines import lesson as engine
from ..world import TODAY

POINTS = {"correct": 1.0, "helped": 0.5, "not_yet": 0.0}


def _ready(s: Session) -> None:
    """Sandboxes copied before these tables existed get them here."""
    for table in (M.AnswerLog, M.ChildSummary):
        table.__table__.create(s.connection(), checkfirst=True)


def _answers(s: Session, student_id: str, subject: str) -> list[M.AnswerLog]:
    return list(s.exec(select(M.AnswerLog).where(M.AnswerLog.student_id == student_id, M.AnswerLog.subject == subject,
                                                 M.AnswerLog.date == TODAY.isoformat()).order_by(M.AnswerLog.id)))


def _summary(s: Session, student_id: str, subject: str) -> M.ChildSummary:
    found = s.exec(select(M.ChildSummary).where(M.ChildSummary.student_id == student_id, M.ChildSummary.subject == subject,
                                                M.ChildSummary.date == TODAY.isoformat())).first()
    return found or M.ChildSummary(student_id=student_id, subject=subject, date=TODAY.isoformat(),
                                   total=len(engine.content(subject)["steps"]))


def _recount(s: Session, student_id: str, subject: str, status: str | None = None) -> M.ChildSummary:
    s.flush()
    rows = _answers(s, student_id, subject)
    questions = [r for r in rows if r.kind == "question" and r.outcome]
    summary = _summary(s, student_id, subject)
    summary.answered = len(questions)
    summary.score = round(100 * sum(POINTS[r.outcome] for r in questions) / len(questions)) if questions else None
    summary.hard = [r.idea for r in questions if r.outcome != "correct"]
    summary.doubts = sum(r.kind == "doubt" for r in rows)
    summary.flag = any(r.kind == "safety" for r in rows)
    summary.status = status or ("completed" if summary.answered >= summary.total else "in_progress")
    s.add(summary)
    return summary


def record(s: Session, student_id: str, subject: str, before: dict, after: dict, said: str) -> None:
    """Save the question this turn was about, if it was answered or tried."""
    _ready(s)
    step_id = before["step"]
    result = after["results"].get(step_id)
    if not result or result == before["results"].get(step_id):
        return
    row = next((r for r in _answers(s, student_id, subject) if r.kind == "question" and r.question == step_id), None) \
        or M.AnswerLog(student_id=student_id, subject=subject, date=TODAY.isoformat(), kind="question", question=step_id,
                       idea=engine.step_by_id(step_id, subject)["idea"])
    finished = after["step"] != step_id or after["done"]
    row.tries, row.said = result["tries"], said[:300]
    row.outcome = ("correct" if result["first"] else "helped") if result["ok"] else "not_yet" if finished else None
    s.add(row)
    _recount(s, student_id, subject)


def note(s: Session, student_id: str, subject: str, kind: str, question: str, said: str) -> None:
    """A doubt the child asked, or something the teacher should know about."""
    _ready(s)
    s.add(M.AnswerLog(student_id=student_id, subject=subject, date=TODAY.isoformat(), kind=kind, question=question, said=said[:300]))
    _recount(s, student_id, subject)


def end(s: Session, student_id: str, subject: str) -> None:
    """The child stopped for today. What was done is already saved."""
    _ready(s)
    if _answers(s, student_id, subject):
        summary = _recount(s, student_id, subject)
        if summary.answered < summary.total:
            summary.status = "ended_early"


def today(s: Session, students: list[M.Student], subject: str) -> list[dict]:
    """Saved results from today's real lessons, those needing a word first."""
    _ready(s)
    names = {c.id: c.name for c in students}
    rows = s.exec(select(M.ChildSummary).where(M.ChildSummary.date == TODAY.isoformat(), M.ChildSummary.subject == subject)).all()
    out = [{"id": r.student_id, "name": names[r.student_id], "answered": r.answered, "total": r.total, "score": r.score,
            "status": r.status, "hard": r.hard, "doubts": r.doubts, "flag": r.flag} for r in rows if r.student_id in names]
    return sorted(out, key=lambda r: (not r["flag"], r["score"] if r["score"] is not None else 101))
