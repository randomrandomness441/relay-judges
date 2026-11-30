"""What a class teacher would know about one child in one subject: a judgement, what the child can do, the gap
(with what the child actually said), and one question the parent can ask at home, with its right answer.

The right answer matters: a parent who did not study the subject can still check it.
"""
from ..engines import lesson as engine

# One home question and its answer for every idea Relay tracks.
CONCEPT_CHECK = {
    1: ("पौधे को बढ़ने के लिए क्या-क्या चाहिए?", "धूप और पानी"),
    2: ("पौधा अपना खाना कहाँ बनाता है?", "पत्तों में"),
    3: ("पत्ते का हरा रंग क्या काम करता है?", "वह धूप पकड़ता है"),
    4: ("खाना बनाने के लिए पत्ता हवा से क्या लेता है?", "कार्बन डाइऑक्साइड गैस"),
    5: ("पत्ता कौन सी गैस बाहर छोड़ता है?", "ऑक्सीजन"),
    6: ("पौधे को खाना बनाने के लिए कौन सी तीन चीज़ें चाहिए?", "पानी, हवा और धूप"),
    7: ("पत्ते में हवा कहाँ से अंदर जाती है?", "पत्ते के छोटे-छोटे छेदों से"),
    8: ("जड़ से पानी ऊपर कौन ले जाता है?", "ज़ाइलम नाम की नलियाँ"),
    9: ("पत्ते में बना खाना पूरे पौधे में कौन ले जाता है?", "फ्लोएम नाम की नलियाँ"),
    10: ("क्या पौधे भी साँस लेते हैं?", "हाँ, लेते हैं"),
}
STEP_CHECK = {
    "sci": {
        "check": CONCEPT_CHECK[2],
        "air": CONCEPT_CHECK[4],
        "make": ("धूप, पानी और हवा से पत्ता क्या बनाता है?", "अपना खाना"),
        "why": ("अँधेरे में रखा पौधा कमज़ोर क्यों हो जाता है?", "धूप नहीं मिली, तो खाना नहीं बना"),
        "new": ("पौधे को धूप-पानी मिले पर कार्बन डाइऑक्साइड न मिले, तो क्या खाना बनेगा?", "नहीं बनेगा"),
        "recall": CONCEPT_CHECK[5],
    },
    "math": {
        "check": ("आधे का आधा कितना होता है?", "एक चौथाई"),
        "times": ("तीन लोगों को आधी-आधी रोटी दें, तो कुल कितनी रोटी लगेगी?", "डेढ़ रोटी"),
        "part": ("आधी रोटी का आधा, पूरी रोटी का कितना हिस्सा है?", "एक चौथाई"),
        "why": ("आधे का आधा, आधे से छोटा क्यों होता है?", "क्योंकि हिस्से का भी हिस्सा लिया"),
        "new": ("एक तिहाई रोटी का आधा, पूरी रोटी का कितना होगा?", "एक बटा छह"),
        "recall": ("एक चौथाई का आधा कितना होता है?", "एक बटा आठ"),
    },
}
WORDS = {"good": "अच्छा चल रहा है", "ok": "ठीक, थोड़ा साथ चाहिए", "low": "साथ चाहिए", "none": "अभी पता नहीं"}


def build(key: str, data: dict, state: dict | None, history: list[dict], direction: str,
          name: str, girl: bool) -> dict:
    """`history` is the ideas of earlier days: text, level 0-4, and a check question with its answer."""
    g = lambda boy, female: female if girl else boy
    subject = data["name"]
    good, gaps = [], []
    today = [i for i in data["ideas"] if i["mark"] != "todo" and state]
    for item in sorted(today, key=lambda i: i["mark"] != "open"):  # unsolved gaps first
        step = engine.step_by_id(item["id"], key)
        label = "सीखी बात को नए सवाल में लगाना" if item["id"] == "new" else step["idea"]
        if item["mark"] == "own":
            good.append(label)
        else:
            wrong = next((t["said"] for t in state["trail"] if t["idea"] == step["idea"] and t["kind"] != "ok"), None)
            question, answer = STEP_CHECK[key][item["id"]]
            gaps.append({"text": label, "said": wrong, "q": question, "a": answer, "open": item["mark"] == "open"})
    own_today, gap_today = len(good), len(gaps)
    for idea in sorted(history, key=lambda i: -i["level"]):
        if idea["level"] >= 3:
            good.append(idea["text"])
    for idea in sorted(history, key=lambda i: i["level"]):
        if idea["level"] < 3:
            gaps.append({"text": idea["text"], "said": None, "q": idea["q"], "a": idea["a"], "open": False})

    if today:
        if not gap_today and state["done"]:
            level, verdict = "good", f"आज {subject} में {name} ने बहुत अच्छा किया।"
        elif own_today:
            level, verdict = "ok", f"{subject} में {name} कुछ बातें पकड़ {g('चुका', 'चुकी')} है, कुछ पर अभी साथ चाहिए।"
        elif gap_today:
            level, verdict = "low", f"{subject} में अभी {name} को आपके और टीचर के साथ की ज़रूरत है।"
        else:
            level, verdict = "ok", f"{subject} में आज {name} अच्छा कर {g('रहा', 'रही')} है, पाठ अभी बीच में है।"
    elif history:
        if direction == "up":
            level, verdict = "good", f"{subject} में {name} पिछले दिनों से लगातार सुधर {g('रहा', 'रही')} है, यह अच्छी खबर है।"
        elif direction == "down":
            level = "ok" if good else "low"
            verdict = (f"{subject} में {name} की शुरुआत अच्छी रही है, पर पिछले दो दिन से थोड़ा साथ चाहिए।" if good
                       else f"{subject} में {name} को अभी साथ चाहिए।")
        else:
            level, verdict = ("good" if not gaps else "ok"), f"{subject} में {name} ठीक चल {g('रहा', 'रही')} है।"
    else:
        level = "none"
        verdict = (f"{subject} के बारे में मैं अभी पक्का नहीं बता सकता, क्योंकि {name} ने रिले पर {subject} का "
                   "कोई सवाल अभी नहीं किया है।")
    first = next(iter(STEP_CHECK[key].values()))
    check = {"q": gaps[0]["q"], "a": gaps[0]["a"]} if gaps else {"q": first[0], "a": first[1]}
    return {"key": key, "name": subject, "level": level, "word": WORDS[level], "verdict": verdict,
            "good": list(dict.fromkeys(good)), "gaps": gaps, "check": check,
            "state": data["state"], "topic": data["topic"], "minutes": data["minutes"]}


def as_text(card: dict) -> str:
    """The card as the model reads it: one subject, nothing from any other."""
    lines = [f"[{card['name']}] हाल: {card['verdict']}",
             f"[{card['name']}] आता है: {'; '.join(card['good'][:3]) or 'अभी पता नहीं'}"]
    for gap in card["gaps"][:2]:
        said = f" (बच्चे ने “{gap['said']}” कहा था)" if gap["said"] else ""
        lines.append(f"[{card['name']}] कमी: {gap['text']}{said}। घर पर पूछें: {gap['q']} सही जवाब: {gap['a']}")
    if not card["gaps"]:
        lines.append(f"[{card['name']}] घर पर पूछें: {card['check']['q']} सही जवाब: {card['check']['a']}")
    status = {"todo": "अभी बाकी है", "doing": "बीच में है", "done": "पूरा हो गया"}[card["state"]]
    lines.append(f"[{card['name']}] आज का होमवर्क '{card['topic']}', {card['minutes']} मिनट: {status}")
    return "\n".join(lines)
