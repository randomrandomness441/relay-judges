"""The teacher's week view: the class as a whole, and one child. Percentages are for the teacher only."""
from sqlmodel import Session

from ..engines import lesson as engine
from ..errors import missing
from . import common, history, lesson

SECURE = 3  # idea level (0-4) counted as secure


def _avg(values: list) -> int | None:
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values)) if values else None


def _standing(rows: list[dict]) -> dict:
    scores = [d["score"] for d in rows if d["score"] is not None]
    done, of, average, moved = len(scores), len(rows), _avg(scores), history.change(scores)
    reasons = []
    if of - done >= 2:
        reasons.append(f"{of - done} दिन होमवर्क छूटा")
    if average is not None and average < 45:
        reasons.append(f"औसत समझ {average}%")
    if moved <= -10:
        reasons.append(f"समझ {-moved} अंक गिरी")
    if reasons:
        flag = "help"
    elif average is None or average < 65 or of - done == 1:
        flag = "watch"
        reasons = [f"औसत समझ {average}%" if average is not None and average < 65 else "1 दिन होमवर्क छूटा"]
    else:
        flag = "good"
        reasons = [f"{moved} अंक सुधार" if moved >= 8 else "नियमित और ठीक"]
    return {"done": done, "of": of, "average": average, "change": moved, "flag": flag, "reason": " · ".join(reasons)}


def _check(subject: str) -> None:
    if subject not in engine.lessons():
        raise missing("Lesson")


def class_week(s: Session, section_id: str, subject: str) -> dict:
    _check(subject)
    roster = common.roster(s, section_id)
    if not roster:
        raise missing("Class")
    each = {c.id: history.days(s, c, subject) for c in roster}
    first = each[roster[0].id]
    days = []
    for n, day in enumerate(first):
        scores = [each[c.id][n]["score"] for c in roster if n < len(each[c.id])]
        days.append({"day": day["day"], "topic": day["topic"], "done": sum(x is not None for x in scores),
                     "total": len(roster), "average": _avg(scores)})
    ideas: dict[str, list[int]] = {}
    for child in roster:
        for idea in history.ideas(s, child, subject):
            ideas.setdefault(idea["text"], []).append(idea["level"])
    concepts = sorted(({"text": text, "secure": round(100 * sum(v >= SECURE for v in levels) / len(levels)),
                        "weak": sum(v <= 1 for v in levels)} for text, levels in ideas.items()), key=lambda c: c["secure"])
    students = [{"id": c.id, "name": c.name, "roll": c.roll, **_standing(each[c.id])} for c in roster]
    students.sort(key=lambda x: (("help", "watch", "good").index(x["flag"]), x["average"] or 0, x["roll"]))
    overall = [d["average"] for d in days if d["average"] is not None]
    return {"section": section_id, "subject": subject, "days": days, "total": len(roster),
            "completion": round(100 * sum(d["done"] for d in days) / (len(roster) * len(days))) if days else 0,
            "average": _avg(overall), "change": history.change(overall), "concepts": concepts, "students": students,
            "counts": {flag: sum(x["flag"] == flag for x in students) for flag in ("help", "watch", "good")},
            "sample": True}


def child_week(s: Session, student_id: str, subject: str) -> dict:
    _check(subject)
    child = lesson._check(s, student_id, subject)
    whole = class_week(s, child.section_id, subject)
    rows = history.days(s, child, subject)
    days = [{**d, "class_average": whole["days"][n]["average"]} for n, d in enumerate(rows)]
    ideas = history.ideas(s, child, subject)
    weakest = min(ideas, key=lambda i: i["level"], default=None)
    standing = _standing(rows)
    if standing["of"] - standing["done"] >= 2:
        action = "पहले नियमितता: बच्चे से और घर पर बात कीजिए कि होमवर्क किस वजह से छूट रहा है।"
    elif weakest and weakest["level"] < SECURE:
        action = f"“{weakest['text']}” दोबारा कराइए। जाँच का सवाल: {weakest['q']} (उत्तर: {weakest['a']})"
    else:
        action = "यह बच्चा आगे के सवाल के लिए तैयार है। इससे किसी साथी को समझाने को कहिए।"
    return {"name": child.name, "roll": child.roll, "days": days, **standing, "class_average": whole["average"],
            "ideas": [{"text": i["text"], "level": i["level"]} for i in sorted(ideas, key=lambda i: i["level"])],
            "action": action, "sample": True}
