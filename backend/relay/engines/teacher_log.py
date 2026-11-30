"""Keyless parsing of a teacher's spoken log (fallback rules in docs/teacher_agent_prompt.md)."""
import re

from . import text as T
from .curriculum import Curriculum

SECTION_KEYWORDS = {
    "10.1": ["how do plants grow", "grow", "badhte", "badhna", "gamle", "gamla"],
    "10.2.1": ["leaves", "leaf", "patte", "patton", "patta", "food factory", "starch", "chlorophyll"],
    "10.2.2": ["air", "hawa", "carbon dioxide", "co2", "oxygen"],
    "10.2.3": ["equation", "photosynthesis", "prakash sanshleshan", "glucose"],
    "10.2.4": ["stomata", "gas exchange", "pores", "chhed"],
    "10.3.1": ["xylem", "water transport", "minerals", "paani upar"],
    "10.3.2": ["phloem", "transport of food", "food transport"],
    "10.4": ["respiration", "respire", "saans"],
    "8.1": ["multiply", "multiplication", "guna"],
    "8.2": ["divide", "division", "bhaag", "reciprocal"],
    "8.3": ["word problem", "word problems", "sawaal"],
}
# The same topics as speech recognition writes them in Hindi.
for _number, _words in {
    "10.2.1": ["पत्तियां", "पत्तियाँ", "लीव्स", "लीफ"], "10.2.2": ["एयर", "वायु"],
    "10.2.3": ["फोटोसिंथेसिस", "फ़ोटोसिंथेसिस", "फोटो सिंथेसिस", "प्रकाश संश्लेषण", "इक्वेशन"],
    "10.2.4": ["स्टोमेटा", "रंध्र"], "10.3.1": ["ज़ाइलम", "जाइलम", "खनिज"], "10.3.2": ["फ्लोएम", "फ्लोयम"],
    "10.4": ["श्वसन", "रेस्पिरेशन"], "8.1": ["गुणा", "मल्टीप्लिकेशन", "मल्टीप्लाई"], "8.2": ["डिवीजन", "डिवीज़न", "भाग देना", "भिन्न का भाग"],
    "8.3": ["इबारती", "वर्ड प्रॉब्लम"],
}.items():
    SECTION_KEYWORDS[_number] += _words
ACTIVITY_KEYWORDS = {
    "10.1": ["three pots", "teen gamle", "grow test"],
    "10.2": ["starch test", "iodine"],
    "10.3": ["activity 10 3", "patches", "variegated"],
    "10.4": ["caustic soda", "caustic"],
    "10.5": ["oxygen wala", "bubbles", "bulbule", "funnel"],
    "10.6": ["microscope", "leaf peel"],
    "10.7": ["red ink", "laal syahi"],
    "10.8": ["lime water", "chune ka paani", "moong"],
}
_NO_CLASS = ["test tha", "chutti", "period nahi", "class nahi", "nahi padhaya", "holiday", "no class"]
_EXAMPLE = re.compile(r"\b(?:bola|example(?:\s+diya)?|jaise)\b[\s:,\-]*(?:ki\s+)?([^.।!?\n]+)", re.I)


def _activity_id(cur: Curriculum, number: str) -> str | None:
    return next((i for i, a in cur.activities.items() if a["number"] == number), None)


def examples(transcript: str) -> list[str]:
    out = []
    for match in _EXAMPLE.finditer(transcript):
        phrase = match.group(1).strip(" \"'")
        if len(phrase.split()) >= 2:
            out.append(phrase)
    return out


def parse(cur: Curriculum, transcript: str, subject: str = "science", section: str | None = None) -> dict:
    said = (transcript or "").strip()
    norm = T.normalise(said)
    named = re.search(r"\b([6-8])\s?([a-f])\b", said, re.I)
    result = {"intent": "lesson_report", "section": (named.group(1) + named.group(2).upper()) if named else section,
              "pages": None, "sections_covered": [], "activities_done": [], "teacher_examples": examples(said),
              "confidence": 0.0}
    leaf = cur.leaf_sections(subject)

    activities = [aid for number, words in ACTIVITY_KEYWORDS.items()
                  if subject == "science" and T.has_any(norm, words) and (aid := _activity_id(cur, number))]
    for number in re.findall(r"activity\s*(\d+\.\d+)", said, re.I):
        aid = _activity_id(cur, number)
        if aid and aid not in activities and subject == "science":
            activities.append(aid)

    pages = re.search(r"(?:pages?|pg|panna|पेज)\.?\s*(\d+)(?:\s*(?:se|to|-|–|से)\s*(\d+))?", said, re.I)
    # The teacher's own analogy must not decide which section was taught.
    core = T.normalise(_EXAMPLE.sub(" ", said))
    numbered = [s for s in leaf if re.search(rf"(?<![\d.]){re.escape(cur.number(s))}(?![\d.]*\d)", said)]
    keyword = [s for s in leaf if T.has_any(core, SECTION_KEYWORDS.get(cur.number(s), []))]
    from_activity = [s for s in leaf if set(cur.sections[s].get("activity_ids", [])) & set(activities)]

    found: list[str] = []
    if pages:
        first, last = int(pages.group(1)), int(pages.group(2) or pages.group(1))
        first, last = min(first, last), max(first, last)
        result["pages"] = f"{first}-{last}" if last != first else str(first)
        starts: dict[int, list[str]] = {}
        for s in leaf:
            start = cur.sections[s]["pages"]["start"]
            if start is not None and first <= start <= last:
                starts.setdefault(start, []).append(s)
        for start, group in starts.items():
            # Two sections can open on the same page; on the last page keep only those with evidence.
            if start == last and len(group) > 1:
                group = [s for s in group if s in keyword or s in from_activity] or group[:1]
            found += group
        if not found:
            found = [s for s in leaf if (p := cur.sections[s]["pages"]) and p["start"] and p["start"] <= first <= p["end"]][:1]
        found += [s for s in numbered + from_activity if s not in found]
        result["confidence"] = 0.9
    elif numbered or from_activity or keyword:
        found = numbered or sorted(set(from_activity + keyword), key=leaf.index)
        result["confidence"] = 0.9 if numbered else 0.7

    if not found and T.has_any(norm, _NO_CLASS):
        return {**result, "intent": "no_class", "confidence": 0.9}
    result["sections_covered"] = sorted(set(found), key=leaf.index)
    result["activities_done"] = sorted(activities, key=list(cur.activities).index)
    if not found:
        result["intent"] = "question_or_other"
    return result


def continuity(cur: Curriculum, subject: str, history: list[list[str]], today: list[str]) -> tuple[str, list[str]]:
    """Compare today's sections with earlier confirmed logs (oldest first)."""
    leaf = cur.leaf_sections(subject)
    if not today:
        return "continues", []
    taught = {s for day in history for s in day}
    if not history:
        return "continues", []
    if set(today) <= taught:
        return "revision", []
    reached = max((leaf.index(s) for s in taught if s in leaf), default=-1)
    newest = [leaf.index(s) for s in today if s not in taught]
    gap = [leaf[i] for i in range(reached + 1, max(newest)) if leaf[i] not in today]
    return ("gap", gap) if gap else ("continues", [])
