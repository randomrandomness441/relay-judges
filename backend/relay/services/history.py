"""The last school week for every child, in both subjects. All of it is seeded sample data for the demo.

Science comes from the seeded database (one row per child per day). Maths has no rows there, so it is worked out
here from the child's seeded ability, the same way every time.
"""
import random
from datetime import date

from sqlmodel import Session, select

from .. import models as M
from ..world import HISTORY_DAYS, NO_CLASS_DAY, TODAY
from . import report_app

DAY_HI = {0: "सोम", 1: "मंगल", 2: "बुध", 3: "गुरु", 4: "शुक्र", 5: "शनि", 6: "रवि"}
TOPICS = {
    "sci": dict(zip(HISTORY_DAYS, ("पौधे को क्या चाहिए", "पत्ता: खाना कहाँ बनता है", "पत्ते का हरा रंग",
                                   "दोहराई और टेस्ट", "पौधे और हवा"))),
    "math": dict(zip(HISTORY_DAYS, ("भिन्न क्या है", "बराबर भिन्न", "भिन्न जोड़ना", "", "पूरी संख्या से गुणा"))),
}
# Maths ideas: (what the child should know, a question for home, its answer)
MATH_IDEAS = [
    ("भिन्न बराबर हिस्से बताती है", "एक रोटी के चार बराबर टुकड़े किए, तो एक टुकड़ा कितना हुआ?", "एक चौथाई"),
    ("आधा और दो चौथाई बराबर हैं", "आधी रोटी और दो चौथाई रोटी में कौन ज़्यादा है?", "दोनों बराबर हैं"),
    ("एक जैसे हिस्सों को जोड़ना", "एक चौथाई और एक चौथाई मिलकर कितना होता है?", "आधा"),
    ("भिन्न को पूरी संख्या से गुणा करना", "चार बार एक चौथाई कितना होता है?", "एक पूरा"),
    ("कौन सी भिन्न बड़ी है", "एक तिहाई और एक चौथाई में कौन बड़ा है?", "एक तिहाई"),
]
RIYA_MATH = ([48, 55, 66, 76], [4, 3, 3, 2, 1])  # improving, while her science slipped


def _maths(child: M.Student) -> tuple[dict, list[int]]:
    """({day: score or None}, level 0-4 for each maths idea)"""
    rng = random.Random(f"maths:{child.id}")
    days = [d for d in HISTORY_DAYS if d != NO_CLASS_DAY]
    if child.id == "riya":
        return dict(zip(days, RIYA_MATH[0])), RIYA_MATH[1]
    drift = rng.choice((-6, -2, 0, 2, 5))
    scores = {}
    for n, day in enumerate(days):
        done = rng.random() < 0.55 + child.ability * 0.45
        scores[day] = max(20, min(98, round(child.ability * 90 + 6 + drift * (n - 1.5) + rng.uniform(-9, 9)))) if done else None
    levels = [max(0, min(4, int(child.ability * 4 + rng.uniform(-0.7, 1.2)))) for _ in MATH_IDEAS]
    return scores, levels


def days(s: Session, child: M.Student, subject: str) -> list[dict]:
    """Oldest first. `score` is None when the child did not do that day's homework."""
    if subject == "math":
        scores = _maths(child)[0]
    else:
        rows = s.exec(select(M.StudentDay).where(M.StudentDay.student_id == child.id, M.StudentDay.subject == "science",
                                                 M.StudentDay.date < TODAY.isoformat()).order_by(M.StudentDay.date)).all()
        scores = {date.fromisoformat(r.date): r.understanding_pct for r in rows}
    return [{"date": d.isoformat(), "day": DAY_HI[d.weekday()], "topic": TOPICS["math" if subject == "math" else "sci"].get(d, ""), "score": score}
            for d, score in sorted(scores.items())]


def ideas(s: Session, child: M.Student, subject: str) -> list[dict]:
    """Each idea taught so far with the child's level (0-4) and a question to check it."""
    if subject == "math":
        return [{"text": text, "level": level, "q": q, "a": a}
                for (text, q, a), level in zip(MATH_IDEAS, _maths(child)[1])]
    from .subject_card import CONCEPT_CHECK

    rows = s.exec(select(M.ConceptMastery).where(M.ConceptMastery.student_id == child.id)).all()
    out = []
    for r in sorted(rows, key=lambda r: int(r.concept_id.rsplit("c", 1)[1])):
        number = int(r.concept_id.rsplit("c", 1)[1])
        if r.concept_id.startswith("sci7") and number in report_app.PLAIN:
            q, a = CONCEPT_CHECK[number]
            out.append({"id": r.concept_id, "text": report_app.PLAIN[number], "level": r.level, "q": q, "a": a})
    return out


def change(scores: list[int]) -> int:
    """Last two days against the first two, in points. 0 when there are too few days."""
    return round(sum(scores[-2:]) / 2 - sum(scores[:2]) / 2) if len(scores) >= 3 else 0


def direction(scores: list[int]) -> str:
    if len(scores) < 3:
        return "unknown"
    moved = change(scores)
    return "up" if moved > 7 else "down" if moved < -7 else "same"
