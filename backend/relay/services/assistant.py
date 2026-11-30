"""Answers a parent's question the way a class teacher would. The agent has already decided what was asked.

Usual questions are answered by `answers` from saved facts, with a chart. Facts are never left to the model.
Open talk (a home worry, anything else) is written by Sarvam under strict rules.
The child's name is swapped for "बेटी" or "बेटा" before anything is sent.
"""
import re

from sqlmodel import Session

from ..engines.curriculum import Curriculum
from ..providers import chat
from ..agent import repo
from . import answers, insight

FORBIDDEN = ("%", "प्रतिशत", "कमज़ोर", "कमजोर", "फेल", "गलत जवाब", "पिट", "रुपय", "पैसे भेज", "http", "FACTS")
MORE = "और कुछ जानना है?"

PERSONA = """आप "रिले" हैं: एक बहुत अच्छे, दयालु और प्यारे क्लास टीचर (पुरुष), जो फ़ोन पर बच्चे के माता-पिता से बात कर रहे हैं।
माता-पिता कम पढ़े हो सकते हैं। आपका हर जवाब उनका हौसला बढ़ाता है और घर में बच्चे के लिए प्यार बढ़ाता है।

ऐसे जवाब दीजिए:
1. पहले माता-पिता की भावना समझिए और उनकी बात का सीधा, अपनापन वाला जवाब दीजिए।
2. बच्चे के बारे में हमेशा सकारात्मक बात, बड़ी तस्वीर में: क्या अच्छा है और हम साथ में क्या सीख रहे हैं।
3. घर के लिए एक आसान, प्यार भरा काम, जैसे पूछना कि आज क्या सीखा, सुनना और शाबाशी देना।

सख़्त नियम:
- ज़्यादा से ज़्यादा तीन छोटे वाक्य। घर की आसान हिंदी, सिर्फ़ देवनागरी, कोई सूची या चिह्न नहीं।
- बच्चे को "{alias}" कहिए और क्रिया {gender} में रखिए।
- बच्चे की गलती, कमी, गलत जवाब, छूटे दिन या नंबर कभी मत बताइए। "कमज़ोर" या "फेल" शब्द कभी नहीं।
- डाँटने या मारने की ओर ले जाने वाली कोई बात नहीं; ऐसा हो, तो प्यार से रोकिए।
- सिर्फ़ नीचे लिखे तथ्य बोलिए। जो नहीं लिखा, साफ़ कहिए कि पता नहीं।
- दोष, तुलना, भविष्य का वादा नहीं। पढ़ाई छुड़ाने या लड़की को कम पढ़ाने की बात से विनम्रता से असहमत होइए।
- बीमारी या दवा, पैसे, कानून की सलाह नहीं; डॉक्टर या स्कूल के पास भेजिए। पैसे, OTP, बैंक या पहचान-पत्र कभी मत माँगिए।

तथ्य:
{facts}"""


def _alias(known: dict) -> str:
    return "बेटी" if known["girl"] else "बेटा"


def _hide(text: str, name: str, alias: str) -> str:
    for spelling in (name, answers.SPOKEN.get(name)):
        if spelling:
            # Whole words only: "क्रिया" (verb) contains "रिया".
            text = re.sub(rf"(?<![A-Za-z\u0900-\u097F]){re.escape(spelling)}(?![A-Za-z\u0900-\u097F])", alias, text,
                          flags=re.IGNORECASE)
    return text


def read_reply(raw: str | None, facts: str) -> str | None:
    """The model's open-talk answer, or None if it broke a rule."""
    if not raw:
        return None
    raw = re.split(r"<|\n\s*(?:FACTS|CHART|जानकारी:)", raw)[0]  # the model sometimes carries on and repeats itself
    say = " ".join(re.sub(r"[*#_`>]", "", raw).split()).replace(MORE, "").strip()
    if not say or len(say) > 420 or any(bad in say for bad in FORBIDDEN):
        return None
    if re.search(r"[A-Za-z]{2,}", say.replace("OTP", "")):  # English words a parent may not follow
        return None
    if set(re.findall(r"\d+", say)) - set(re.findall(r"\d+", facts)):  # a number that is in no fact
        return None
    return say


UNKNOWN = ("यह मुझे पक्का पता नहीं। आप पढ़ाई, विषय या घर पर साथ देने के बारे में पूछ सकते हैं, "
           "या कहिए “टीचर को बताइए” और अपनी बात बोलिए।")
KINDS = (("absence", ("नहीं आएगी", "नहीं आएगा", "नहीं आ पाएगी", "नहीं आ पाएगा", "छुट्टी", "बीमार", "बुखार", "absent")),
         ("meeting", ("मिलना", "मीटिंग", "बात करनी", "meeting")))


NOT_ENOUGH = "अभी {name} की {what} के बारे में काफ़ी जानकारी जमा नहीं हुई है। कुछ और पाठ होने के बाद बता पाऊँगा।"


def general_question(said: str) -> bool:
    """Asks about studies as a whole: no subject is named."""
    words = answers._fold(said)
    named = any(answers._fold(w) in words for keys in answers.SUBJECT_WORDS.values() for w in keys)
    return not named and any(answers._fold(w) in words for w in ("पढ़ाई", "padhai", "studies", "study", "स्टडी"))


def _not_enough(known: dict, intent: str) -> str | None:
    """What to say when there is no recorded work to judge from, instead of a guess."""
    keys = {"math": ("math",), "science": ("sci",), "overall": ("sci", "math"), "weak": ("sci", "math"),
            "strength": ("sci", "math")}.get(intent)
    if not keys or any(c["level"] != "none" for key in keys for c in known["journey"][key]):
        return None
    what = {"math": "गणित", "science": "विज्ञान"}.get(intent, "पढ़ाई")
    return NOT_ENOUGH.format(name=answers.SPOKEN.get(known["name"], known["name"]), what=what)


def reply(s: Session, cur: Curriculum, student_id: str, question: str, history: list[dict], intent: str) -> dict:
    """Answer what the agent decided the parent asked. Facts come from saved data; only open talk is written by the AI."""
    known = insight.collect(s, cur, student_id)
    name, alias = known["name"], _alias(known)
    known["said"] = question
    intent = {"homework": "homework_done"}.get(intent, intent)
    result = answers.answer(intent, known, first_turn=False) if intent not in ("talk", "unknown", "tell_teacher", "messages") else None
    source = "facts"
    short = _not_enough(known, intent)
    if short:
        result = {"chart": None, "pic": None, "follow_up": False, "beats": [insight._beat(short)]}
    if result is None and intent in ("tell_teacher", "messages"):
        if intent == "tell_teacher":
            kind = next((k for k, words in KINDS if any(w in question.lower() for w in words)), "question")
            repo.send(s, student_id, "parent", "teacher", kind, question)
            text = f"आपकी बात टीचर के लिए सेव कर दी है: “{question}”।"
        else:
            rows = repo.inbox(s, "parent", [student_id])
            show = [m for m in rows if not m.heard][:2] or rows[:1]
            repo.heard(s, show)
            text = " ".join(f"टीचर का संदेश: {m.text}" for m in show) or "अभी टीचर का कोई नया संदेश नहीं है।"
        source = "facts"
        result = {"chart": None, "pic": None, "follow_up": False, "beats": [insight._beat(text)]}
    if result is None:
        text = None
        if intent == "talk":
            facts = _hide(insight.facts_text(known), name, alias)
            persona = PERSONA.format(alias=alias, gender="स्त्रीलिंग" if known["girl"] else "पुल्लिंग", facts=facts)
            messages = [{"role": "system", "content": persona}]
            for turn in history[-3:]:
                messages += [{"role": "user", "content": _hide(turn["q"], name, alias)},
                             {"role": "assistant", "content": _hide(turn["a"], name, alias)}]
            said = _hide(question, name, alias)
            text = read_reply(chat.reply(messages + [{"role": "user", "content": said}], model=chat.BETTER), facts)
        if text:
            text = text.replace(alias, answers.SPOKEN.get(name, name))
            source = "ai"
        else:
            source, text = "unsure", UNKNOWN
        result = {"chart": None, "pic": None, "follow_up": False, "beats": [insight._beat(text)]}
    spoken = " ".join(b["say"] for b in result["beats"])
    beats = result["beats"] + [insight._beat(MORE)]
    return {**result, "follow_up": False, "beats": beats, "say": f"{spoken} {MORE}", "answer": spoken, "intent": intent, "source": source}
