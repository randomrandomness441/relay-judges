"""What the voice app tells a parent: short Hindi facts from saved lesson data, nothing guessed."""
from sqlmodel import Session

from ..engines import slides
from ..engines.curriculum import Curriculum
from ..world import TODAY
from . import common, student

# One everyday line per concept, to follow "समझ आया कि".
PLAIN = {
    1: "पौधे को धूप और पानी चाहिए", 2: "पौधा अपना खाना पत्तों में बनाता है", 3: "पत्तों का हरा रंग धूप पकड़ता है",
    4: "पौधे हवा से कार्बन डाइऑक्साइड लेते हैं", 5: "पौधे ऑक्सीजन छोड़ते हैं", 6: "पानी, हवा और धूप से खाना बनता है",
    7: "पत्तों के छोटे छेदों से हवा आती-जाती है", 8: "ज़ाइलम पानी को ऊपर ले जाता है",
    9: "फ्लोएम खाने को पूरे पौधे में ले जाता है", 10: "पौधे भी साँस लेते हैं",
}


def _fact(concept_id: str, stage: str) -> dict:
    return {"concept_id": concept_id, "text": PLAIN[int(concept_id.rsplit("c", 1)[1])],
            "scene": slides.scene(concept_id, stage)}


def report(s: Session, cur: Curriculum, student_id: str) -> dict:
    child = student.profile(s, student_id)
    ctx = student.context(s, cur, child)
    today = student.today(s, cur, student_id)
    state = today["science"]["state"]
    row = common.student_day(s, student_id)
    row = None if row is None or row.simulated else row

    results = ((row.progress.get("run") or {}).get("results") or {}) if row else {}
    levels = (row.concept_levels or {}) if row else {}
    seen = [c for c in cur.bank if c in results or c in levels]
    trouble = [c for c in seen if results.get(c, {}).get("misses") or
               (not results.get(c, {}).get("tries") and levels.get(c, 4) == 0)]
    good = [c for c in seen if c not in trouble and
            (results.get(c, {}).get("height", 0) >= 2 or levels.get(c, 0) >= 3)]
    trouble.sort(key=lambda c: -results.get(c, {}).get("misses", 0))

    return {
        "name": today["first_name"], "ready": ctx["mode"] != "waiting", "state": state,
        "streak": today["streak"], "week": today["week"], "done_days": sum(d["done"] for d in today["week"]),
        "date": TODAY.isoformat(),
        "taught": [_fact(c, "reveal") for c in ctx["new"] if c in cur.bank],
        "good": [_fact(c, "reveal") for c in good],
        "trouble": [_fact(c, "hint") for c in trouble],
    }
