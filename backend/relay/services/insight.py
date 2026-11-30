"""What is known about one child, worked out in code (never by the model), with the charts that show it.

Every chart comes with its spoken explanation, so what Relay says always matches what is on screen.
No percentages or ranks reach the parent: days, words and colours only.
"""
from datetime import date

from sqlmodel import Session, select

from .. import models as M
from ..engines import lesson as engine
from ..engines.curriculum import Curriculum
from ..world import TODAY
from . import common, history, lesson, report_app, student, subject_card

SPOKEN = {"Riya": "रिया", "Aman": "अमन", "Pooja": "पूजा"}  # how the names are written and heard in Hindi
DAY_HI = {"MON": "सोम", "TUE": "मंगल", "WED": "बुध", "THU": "गुरु", "FRI": "शुक्र", "SAT": "शनि", "SUN": "रवि"}
LEVELS = {"good": "अच्छी", "ok": "ठीक", "low": "कम", "none": "जानकारी नहीं"}


def _band(pct: int) -> str:
    return "good" if pct >= 70 else "ok" if pct >= 55 else "low"


def _plain(cur: Curriculum, concept_id: str) -> str:
    return report_app._fact(concept_id, "reveal")["text"]


def collect(s: Session, cur: Curriculum, student_id: str) -> dict:
    child = lesson._check(s, student_id)
    name = child.name.split()[0]
    runs = {r.subject: r.state for r in lesson._rows(s, student_id) if r.state["results"]}
    done_today = any(x["done"] for x in runs.values())
    week = [{"day": DAY_HI.get(d["day"], d["day"]), "today": d["today"], "done": done_today if d["today"] else d["done"]}  # today counts only if a lesson was finished here
            for d in reversed(student.today(s, cur, student_id)["week"])]

    past = {key: history.days(s, child, key) for key in engine.lessons()}
    scores = {key: [d["score"] for d in rows if d["score"] is not None] for key, rows in past.items()}
    directions = {key: history.direction(values) for key, values in scores.items()}
    direction = directions["sci"]
    journey = {}
    for key, rows in past.items():
        cells = [{"day": d["day"], "topic": d["topic"], "level": "none" if d["score"] is None else _band(d["score"])}
                 for d in rows if d["topic"]]
        level = "none"
        if key in runs and runs[key]["done"]:
            marks = [i["mark"] for i in engine.progress(runs[key], key)]
            level = "good" if marks.count("own") >= 3 else "ok" if "open" not in marks else "low"
        cells.append({"day": "आज", "topic": engine.content(key)["topic"], "level": level})
        journey[key] = cells
    trend = [{"day": c["day"], "level": c["level"]} for c in journey["sci"] if c["level"] != "none"][-6:]

    mastery = s.exec(select(M.ConceptMastery).where(M.ConceptMastery.student_id == student_id)).all()
    known = sorted((r for r in mastery if r.concept_id in cur.bank), key=lambda r: r.concept_id)
    good, practice, tips = [], [], []
    for key, state in runs.items():  # today's evidence comes first
        title = engine.content(key)["subject"]
        for item in engine.progress(state, key):
            if item["mark"] == "own" and item["id"] != "new":
                good.append(f"{title}: {item['label']}")
            elif item["mark"] in ("open", "helped") and item["id"] != "new":
                practice.insert(0 if item["mark"] == "open" else len(practice), f"{title}: {item['label']}")
        tips += [engine.step_by_id(i, key)["parent_try"] for i in engine.needed_help(state)[:1]]
    science = engine.content("sci")["subject"]
    earlier_good = [f"{science}: {_plain(cur, r.concept_id)}" for r in known if r.level >= 3]
    good += earlier_good
    practice += [f"{science}: {_plain(cur, r.concept_id)}" for r in known if r.level <= 2]

    subjects = {}
    for key, content in engine.lessons().items():
        state = runs.get(key)
        subjects[key] = {"name": content["subject"], "topic": content["topic"], "minutes": content["minutes"],
                         "state": "todo" if state is None else "done" if state["done"] else "doing",
                         "ideas": engine.progress(state, key), "learnt": bool(state and engine.learnt(state)),
                         "taught": lesson._taught(s, cur, child.section_id, key)}
    spoken_name = SPOKEN.get(name, name)
    girl = child.gender.lower().startswith("f")
    cards = {key: subject_card.build(key, data, runs.get(key), history.ideas(s, child, key), directions[key],
                                     spoken_name, girl) for key, data in subjects.items()}
    return {"cards": cards, "journey": journey, "directions": directions, "name": name, "grade": s.get(M.ClassSection, child.section_id).grade,
            "girl": girl, "week": week, "days": sum(d["done"] for d in week),
            "trend": trend, "direction": direction, "science_known": earlier_good[:1], "good": list(dict.fromkeys(good))[:4],
            "practice": list(dict.fromkeys(practice))[:4], "subjects": subjects,
            "tip": tips[0] if tips else f"{name} से कहिए कि आज जो सीखा, वह आपको समझाए।"}


# ---- charts, each with the words that explain it ----
def spoken(item: str) -> str:
    """"गणित: आधा" is read aloud as "गणित में, आधा"."""
    return item.replace(": ", " में, ", 1)


def _beat(say: str, focus: int | None = None) -> dict:
    return {"say": say, "focus": focus}


def _status(f: dict) -> tuple[str, str]:
    states = [x["state"] for x in f["subjects"].values()]
    if "done" in states:
        return "good", "आज का एक पाठ पूरा" if states.count("done") == 1 else "आज के दोनों पाठ पूरे"
    return ("ok", "आज का पाठ बीच में") if "doing" in states else ("none", "आज अभी शुरू नहीं")


def overview(f: dict) -> tuple[dict, list]:
    regular = "good" if f["days"] >= 5 else "ok" if f["days"] >= 3 else "low"
    recent = f["trend"][-1]["level"] if f["trend"] else "none"
    moving = {"up": "पहले से बेहतर", "down": "पिछले दिनों से थोड़ी कम", "same": "लगभग वैसी ही", "unknown": ""}[f["direction"]]
    today_level, today = _status(f)
    rows = [{"icon": "📅", "label": "रोज़ पढ़ाई", "value": f"{len(f['week'])} में से {f['days']} दिन", "level": regular},
            {"icon": "💡", "label": "विज्ञान की समझ", "value": moving or LEVELS[recent], "level": "low" if f["direction"] == "down" else recent},
            {"icon": "📘", "label": "आज का होमवर्क", "value": today, "level": today_level}]
    beats = [_beat(f"देखिए, पहली लाइन: इस हफ्ते {len(f['week'])} में से {f['days']} दिन पढ़ाई हुई।", 0),
             _beat(f"दूसरी लाइन समझ की है: विज्ञान में {moving or LEVELS[recent]}।", 1),
             _beat(f"तीसरी लाइन: {today}।", 2)]
    return {"kind": "report", "title": f"{SPOKEN.get(f['name'], f['name'])} की पढ़ाई", "rows": rows}, beats


def trend(f: dict) -> tuple[dict, list]:
    chart = {"kind": "trend", "title": "विज्ञान: दिन-ब-दिन समझ", "days": f["trend"]}
    if not f["trend"]:
        return chart, [_beat("अभी पिछले दिनों की जानकारी नहीं है।")]
    words = {"up": "पिछले दिनों में डंडियाँ ऊँची हुई हैं, यानी समझ बढ़ी है।",
             "down": "पिछले दो दिन डंडी थोड़ी नीची है, यानी थोड़े साथ की ज़रूरत है।",
             "same": "डंडियाँ लगभग बराबर हैं, यानी समझ वैसी ही चल रही है।", "unknown": "अभी कुछ ही दिन की जानकारी है।"}
    last = len(f["trend"]) - 1
    return chart, [_beat("देखिए, हर डंडी एक दिन है। ऊँची और हरी मतलब अच्छी समझ।"), _beat(words[f["direction"]], last)]


def journey(f: dict) -> tuple[dict, list]:
    """Both subjects, day by day. One row is explained at a time."""
    rows, beats = [], [_beat("देखिए, हर गोला एक दिन है। हरा मतलब अच्छी समझ, पीला ठीक, नारंगी में साथ चाहिए, और खाली मतलब काम नहीं हुआ।")]
    words = {"up": "पहले से ऊपर जा रही है", "down": "पिछले दिनों थोड़ी नीचे आई है", "same": "लगभग एक जैसी चल रही है",
             "unknown": "अभी कम दिनों की है"}
    for n, key in enumerate(("sci", "math")):
        name = engine.content(key)["subject"]
        rows.append({"label": f"{'🌱' if key == 'sci' else '🔢'} {name}", "days": f["journey"][key]})
        beats.append(_beat(f"{name} में समझ {words[f['directions'][key]]}।", n))
    return {"kind": "journey", "title": "इस हफ्ते की पढ़ाई", "rows": rows}, beats


def skills(f: dict) -> tuple[dict, list]:
    chart = {"kind": "skills", "title": "क्या आता है, क्या सीखना है", "good": f["good"], "practice": f["practice"]}
    beats = []
    if f["good"]:
        beats.append(_beat(f"देखिए, हरे खाने में वह है जो आता है। जैसे: {spoken(f['good'][0])}।", 0))
    if f["practice"]:
        beats.append(_beat(f"नारंगी खाने में वह है जिस पर अभी काम करना है। जैसे: {spoken(f['practice'][0])}।", 1))
    return chart, beats or [_beat("अभी इसकी जानकारी नहीं है।")]


def week(f: dict) -> tuple[dict, list]:
    missed = [d["day"] for d in f["week"] if not d["done"] and not d["today"]]
    chart = {"kind": "week", "days": f["week"]}
    return chart, [_beat(f"देखिए, पीले गोले वाले {f['days']} दिन पढ़ाई हुई।"
                         + (f" छूटा हुआ दिन: {', '.join(missed)}।" if missed else " पिछला कोई दिन नहीं छूटा।"))]


def subject(f: dict, key: str) -> tuple[dict, list]:
    data = f["subjects"][key]
    chart = lesson._chart(f"{f['name']} · {data['name']}", data["ideas"])
    if data["state"] == "todo":
        return chart, [_beat(f"देखिए, {data['name']} में आज के सारे गोले खाली हैं, क्योंकि पाठ अभी शुरू नहीं हुआ।")]
    beats = [_beat("देखिए, हरा मतलब खुद समझा, पीला मतलब मदद से, लाल मतलब अभी बाकी।")]
    for mark, words in (("open", "लाल वाली बात अभी बाकी है"), ("helped", "पीली बात मदद से समझ आई"), ("own", "यह हरी बात खुद समझ आई")):
        index = next((i for i, x in enumerate(data["ideas"]) if x["mark"] == mark), None)
        if index is not None:
            beats.append(_beat(f"{words}: {data['ideas'][index]['label']}।", index))
            break
    return chart, beats


def helping(f: dict) -> tuple[dict, list]:
    steps = [{"icon": "❓", "label": "पूछिए"}, {"icon": "👂", "label": "सुनिए"}, {"icon": "👏", "label": "शाबाशी दीजिए"}]
    chart = {"kind": "steps", "title": "घर पर पाँच मिनट", "items": steps}
    return chart, [_beat(f"पहला: {f['tip']}", 0), _beat("दूसरा: बीच में टोके बिना सुनिए। आपको जवाब आना ज़रूरी नहीं।", 1),
                   _beat("तीसरा: कोशिश के लिए शाबाशी दीजिए।", 2)]


def clock(f: dict) -> tuple[dict, list]:
    minutes = sum(x["minutes"] for x in f["subjects"].values())
    return {"kind": "clock", "minutes": minutes}, [_beat(f"घड़ी में पीला हिस्सा {minutes} मिनट है, आज के पाठों का समय।")]


CHARTS = {"journey": journey, "overview": overview, "trend": trend, "skills": skills, "week": week, "help": helping, "time": clock,
          "math": lambda f: subject(f, "math"), "science": lambda f: subject(f, "sci")}


def facts_text(f: dict) -> str:
    """What the model may say to a parent: the big picture only. No gaps, counts or the child's answers."""
    lines = [f"कक्षा {f['grade']}। {'लड़की' if f['girl'] else 'लड़का'}।"]
    for key, card in f["cards"].items():
        name = card["name"]
        going = "आगे बढ़ना जारी है" if f["directions"][key] == "up" else "सीखना जारी है"
        lines.append(f"[{name}] {going}।")
        if card["good"]:
            lines.append(f"[{name}] अच्छे से आता है: {card['good'][0]}")
        lines.append(f"[{name}] अभी साथ मिलकर अभ्यास: {card['topic']}")
    return "\n".join(lines)
