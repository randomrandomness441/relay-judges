"""What a good class teacher says to the questions parents usually ask.

Every fact comes from `insight`, so nothing is invented and subjects are never mixed up. Each answer gives the
direct reply first, then explains the chart part by part, then one thing to do or one question back.
"""
import unicodedata

from . import insight
from .insight import _beat

SPOKEN = insight.SPOKEN


def _fold(text: str) -> str:
    """Ignore the dots speech recognition writes inconsistently (ज़/ज, ँ/ं)."""
    return unicodedata.normalize("NFD", text.lower()).replace("़", "").replace("ँ", "ं")


# Speech recognition writes English subject names in many ways.
SUBJECT_WORDS = {
    "math": ("गणित", "maths", "math", "मैथ", "मेथ", "मॅथ", "हिसाब", "जोड़", "घटाव", "गुणा", "पहाड़", "भिन्न"),
    "sci": ("विज्ञान", "साइंस", "साईंस", "साइन्स", "सांइस", "साय॑स", "science"),
}


def answer(intent: str, f: dict, first_turn: bool) -> dict | None:
    """{"chart": key|None, "pic", "beats", "follow_up"} for a known question, else None.

    A parent hears the big picture, kindly: never counts, wrong answers or missed days, which can turn into
    scolding at home. A question to try appears only when the parent asks for one.
    """
    n = SPOKEN.get(f["name"], f["name"])
    g = lambda boy, girl: girl if f["girl"] else boy
    cards = f["cards"]
    sci, maths = f["subjects"]["sci"], f["subjects"]["math"]
    said = _fold(f.get("said", ""))
    named = [k for k in ("sci", "math") if any(_fold(w) in said for w in SUBJECT_WORDS[k])]
    praise = f"रोज़ बस पाँच मिनट उससे पूछिए कि आज क्या सीखा, ध्यान से सुनिए, और शाबाशी दीजिए।"
    days = sum(d["done"] for d in f["week"])

    def out(beats, pic=None, ask=None, chart=None):
        if ask:
            beats = beats + [_beat(ask)]
        return {"chart": chart, "pic": pic, "beats": beats, "follow_up": bool(ask)}

    def moving(card) -> str:
        key = card["key"]
        if f["directions"][key] == "up":
            return f"{n} {card['name']} में लगातार आगे बढ़ {g('रहा', 'रही')} है, यह बहुत अच्छी खबर है।"
        if card["level"] == "good":
            return f"{n} {card['name']} में बहुत अच्छा कर {g('रहा', 'रही')} है।"
        if card["level"] == "none":
            return f"{card['name']} में {n} अभी शुरुआत कर {g('रहा', 'रही')} है।"
        return f"{n} {card['name']} में कोशिश कर {g('रहा', 'रही')} है, और थोड़े साथ से और अच्छा करेगी।".replace("करेगी", g("करेगा", "करेगी"))

    def word(card) -> str:
        if f["directions"][card["key"]] == "up":
            return "आगे बढ़ रही है".replace("रही", g("रहा", "रही"))
        return {"good": "बहुत अच्छा", "none": "शुरुआत"}.get(card["level"], "सीख रहे हैं")

    def row(card):
        good = card["level"] == "good" or f["directions"][card["key"]] == "up"
        return {"icon": "🌱" if card["key"] == "sci" else "🔢", "label": card["name"], "value": word(card),
                "level": "good" if good else "ok"}

    def overall_pic():
        return {"kind": "report", "title": f"{n} की पढ़ाई", "rows": [row(cards["sci"]), row(cards["math"])]}

    def subject_pic(card):
        rows = [{"icon": "⭐", "label": "यह आता है", "value": card["good"][0], "level": "good"}] if card["good"] else []
        rows.append({"icon": "🌱", "label": "अभी सीख रहे हैं", "value": card["topic"], "level": "ok"})
        return {"kind": "report", "title": f"{n}: {card['name']}", "rows": rows}

    def one_subject(card):
        beats = [_beat(moving(card))]
        if card["good"]:
            beats.append(_beat(f"उसे यह अच्छे से आता है: {card['good'][0]}।", 0))
        beats.append(_beat(f"अभी हम “{card['topic']}” का अभ्यास साथ मिलकर कर रहे हैं।", len(beats) - 1))
        beats.append(_beat(praise))
        return out(beats, subject_pic(card), chart=card["key"])

    # The subject still growing most is where a gentle word helps.
    growing = min(cards.values(), key=lambda c: (f["directions"][c["key"]] == "up", {"low": 0, "ok": 1, "none": 2, "good": 3}[c["level"]]))
    if intent in ("math", "science"):
        return one_subject(cards["math" if intent == "math" else "sci"])
    if intent in ("overall", "trend"):
        if intent != "overall" and len(named) == 1:
            return one_subject(cards[named[0]])
        lead = (f"खुशी की बात है, {n} मन लगाकर पढ़ाई से जुड़ी है।".replace("जुड़ी", g("जुड़ा", "जुड़ी")) if days >= 3
                else f"{n} में सीखने की पूरी काबिलियत है।")
        beats = [_beat(lead), _beat(moving(cards["math"]), 1), _beat(moving(cards["sci"]), 0), _beat(praise)]
        ask = f"आप बताइए, घर पर {n} पढ़ाई की कोई बात करती है?".replace("करती", g("करता", "करती")) if first_turn else None
        return out(beats, overall_pic(), ask, chart="overview")
    if intent == "strength":
        strong = [cards[k] for k in (named or ("math", "sci")) if cards[k]["good"]]
        if not strong:
            return out([_beat(f"{n} हर दिन कुछ नया सीख {g('रहा', 'रही')} है। एक-दो पाठ के बाद और बताऊँगा।")])
        beats = [_beat(f"{c['name']} में {n} को यह अच्छे से आता है: {c['good'][0]}।", i) for i, c in enumerate(strong)]
        beats.append(_beat("आज इसी बात पर शाबाशी दीजिए, इससे हिम्मत बढ़ती है।"))
        pic = {"kind": "report", "title": f"{n} की खूबियाँ", "rows": [
            {"icon": "⭐", "label": c["name"], "value": c["good"][0], "level": "good"} for c in strong]}
        return out(beats, pic, chart="skills")
    if intent == "weak" and len(named) != 1:
        other = cards["math" if growing["key"] == "sci" else "sci"]
        rows = [{"icon": "🌱" if c["key"] == "sci" else "🔢", "label": c["name"], "level": "ok" if c is growing else "good",
                 "value": "थोड़ा साथ चाहिए" if c is growing else
                 ("आगे बढ़ " + g("रहा", "रही") + " है" if f["directions"][c["key"]] == "up" else "अच्छा चल रहा है")}
                for c in (other, growing)]
        return out([_beat(moving(other) if f["directions"][other["key"]] == "up" else f"{other['name']} में {n} का काम अच्छा चल रहा है।", 0),
                    _beat(f"{growing['name']} में अभी थोड़ा और साथ चाहिए। हम “{growing['topic']}” का अभ्यास करा रहे हैं।", 1),
                    _beat("चाहें तो पूछिए, घर पर कैसे साथ दें।")],
                   {"kind": "report", "title": f"{n}: दोनों विषय", "rows": rows}, chart="skills")
    if intent == "weak":
        card = cards[named[0]]
        return out([_beat("हर बच्चा कोई बात जल्दी और कोई धीरे सीखता है, यह बिल्कुल ठीक है।"),
                    _beat(f"अभी {card['name']} में “{card['topic']}” का थोड़ा और अभ्यास अच्छा रहेगा, और वह हम करा रहे हैं।", len(card["good"][:1])),
                    _beat(praise)], subject_pic(card), chart="skills")
    if intent == "home_question":
        card = cards[named[0]] if len(named) == 1 else growing
        check = card["check"]
        return out([_beat("इसे परीक्षा नहीं, खेल की तरह पूछिए।"),
                    _beat(f"पूछिए: “{check['q']}” सही जवाब है: {check['a']}।", 0),
                    _beat("जवाब न आए तो भी कोशिश की शाबाशी दीजिए, और कल फिर पूछिए।", 0)],
                   {"kind": "ask", "title": f"खेल-खेल में: {card['name']}", "q": check["q"], "a": check["a"]}, chart=card["key"])
    if intent == "week_topics":
        keys = named or ["sci", "math"]
        beats, rows = [], []
        for i, key in enumerate(keys):
            topics = [c["topic"] for c in f["journey"][key][:-1]]
            beats.append(_beat(f"{cards[key]['name']} में इस हफ्ते यह पढ़ा: {', '.join(topics)}। आज का विषय है: {cards[key]['topic']}।", i))
            rows.append({"icon": "🌱" if key == "sci" else "🔢", "label": cards[key]["name"], "value": cards[key]["topic"], "level": "good"})
        return out(beats, {"kind": "report", "title": "आज का विषय", "rows": rows}, chart="journey")
    if intent == "regular":
        line = (f"{n} इस हफ्ते अच्छे से पढ़ाई से जुड़ी रही।".replace("जुड़ी रही", g("जुड़ा रहा", "जुड़ी रही")) if days >= 3
                else "रोज़ का एक छोटा, तय समय बना लें, तो आदत आराम से बन जाएगी।")
        return out([_beat(line), _beat(praise)])
    if intent in ("homework_done", "homework_what", "class_taught"):
        status = {"todo": "अभी करना है", "doing": "चल रहा है", "done": "हो गया"}
        data = [sci, maths]
        if all(d["state"] == "done" for d in data):
            lead = "आज का होमवर्क पूरा हो गया है। उसे शाबाशी ज़रूर दीजिए।"
        elif intent == "class_taught":
            lead = "आज के विषय ये हैं।"
        else:
            lead = "आज दो छोटे होमवर्क हैं। आराम से बैठने का थोड़ा समय दीजिए।"
        beats = [_beat(lead)] + [_beat(f"{d['name']} में: {d['topic']}।", i) for i, d in enumerate(data)]
        pic = {"kind": "report", "title": "आज का होमवर्क", "rows": [
            {"icon": "🌱" if i == 0 else "🔢", "label": f"{d['name']}: {d['topic']}",
             "value": f"{status[d['state']]} · {d['minutes']} मिनट", "level": "good" if d["state"] == "done" else "ok"}
            for i, d in enumerate(data)]}
        return out(beats, pic, chart="homework")
    if intent == "help":
        pic, _ = insight.CHARTS["help"](f)
        card = cards[named[0]] if len(named) == 1 else growing
        return out([_beat("आपको पढ़ाना नहीं है, बस पाँच मिनट प्यार से साथ बैठना है।"),
                    _beat(f"पहला: पूछिए, आज {card['name']} में क्या सीखा? अभी “{card['topic']}” चल रहा है।", 0),
                    _beat("दूसरा: बीच में टोके बिना सुनिए।", 1), _beat("तीसरा: कोशिश के लिए शाबाशी दीजिए।", 2)], pic, chart="help")
    if intent == "time":
        total = sci["minutes"] + maths["minutes"]
        cap = 40 if f["grade"] <= 5 else 60
        return out([_beat(f"आज के लिए लगभग {total} मिनट काफ़ी हैं। कक्षा {f['grade']} में दिन में {cap} मिनट से ज़्यादा ज़रूरी नहीं। "
                          "सुबह या शाम, वह समय चुनिए जो रोज़ आराम से निभ सके।")])
    gentle = {
        "girl_education": [f"आपने यह बात बताई, अच्छा किया। {n} को पढ़ाना बहुत ज़रूरी है।",
                           "चौदह साल तक पढ़ना हर बच्चे का, लड़की हो या लड़का, कानूनी हक़ है।",
                           "पढ़ी-लिखी बेटी पूरे घर का सहारा बनती है।".replace("पढ़ी-लिखी बेटी", g("पढ़ा-लिखा बेटा", "पढ़ी-लिखी बेटी")).replace("बनती", g("बनता", "बनती")),
                           "उसके पिताजी से कहिए कि एक शाम खुद उससे पूछें कि आज क्या सीखा।"],
        "no_time": ["आप काम से थककर भी पूछ रहे हैं, यह बहुत बड़ी बात है।",
                    "लंबा समय ज़रूरी नहीं। खाते समय बस पूछ लीजिए, आज क्या सीखा, और शाबाशी दीजिए।",
                    "घर में कोई और बड़ा हो, तो वे भी सुन सकते हैं।"],
        "sibling": ["छोटे भाई-बहन वाले घर में यह आम बात है।",
                    f"{n} को ही छोटे का टीचर बना दीजिए। वह समझाएगी, तो उसकी अपनी बात पक्की होगी।".replace("समझाएगी", g("समझाएगा", "समझाएगी"))],
        "behind": ["आपकी चिंता आपके प्यार की निशानी है।", f"घबराने की ज़रूरत नहीं, {n} सीख {g('रहा', 'रही')} है।", praise],
        "fear": ["डर लगना आम बात है, इसमें बच्चे की कोई गलती नहीं।",
                 "पहले उससे वह बात पूछिए जो उसे अच्छी लगती है, और खुलकर शाबाशी दीजिए।",
                 "उससे कहिए कि गलत जवाब से ही सीखते हैं।"],
        "cannot_teach": ["आपको पढ़ा-लिखा होना ज़रूरी नहीं। आपका साथ ही सबसे बड़ी मदद है।",
                         "उससे कहिए कि आज जो सीखा, वह आपको सिखाए।", "ध्यान से सुनिए और शाबाशी दीजिए।"],
        "stuck": ["अच्छा हुआ आपने बताया। अटकना सीखने का ही हिस्सा है।",
                  "उससे कहिए, कोई बात नहीं, हम फिर कोशिश करेंगे।", "मैं पाठ में इसे आसान तरीके से दोबारा कराऊँगा।"],
        "worry": ["आपकी चिंता समझता हूँ। बहुत से घरों में ऐसा होता है।",
                  "प्यार से एक छोटा समय तय कीजिए, जैसे खाने के बाद बीस मिनट, और तब आप भी पास बैठिए।",
                  "जब वह बैठे, तो उसी बात की तारीफ़ कीजिए।"],
        "scold": ["मैं समझता हूँ, कभी गुस्सा आ जाता है। पर डाँट या मार से बच्चा पढ़ाई से डरने लगता है।",
                  "थोड़ा रुकिए, पास बैठिए, और पहले उसकी बात सुनिए। प्यार से कही बात ज़्यादा याद रहती है।"],
        "tuition": ["अभी ट्यूशन की जल्दी नहीं है।", "पहले कुछ हफ्ते घर पर रोज़ पाँच मिनट प्यार से सुनकर देखिए।",
                    "फिर भी ज़रूरत लगे, तो स्कूल की टीचर से बात कीजिए।"],
        "exam": [f"{n} की तैयारी चल रही है। नतीजे से ज़्यादा ज़रूरी है कि वह बिना डर के पढ़े।",
                 "अच्छी नींद, थोड़ी रोज़ पढ़ाई और आपका भरोसा सबसे ज़्यादा काम आते हैं।"],
        "smart": [f"हर बच्चा सीख सकता है, और {n} भी बहुत अच्छे से सीख सकती है।".replace("सकती है।", g("सकता है।", "सकती है।")),
                  "उसकी मेहनत की तारीफ़ कीजिए, इससे हौसला बढ़ता है।"],
        "ack": [f"बहुत अच्छा। आपका साथ {n} के लिए सबसे बड़ी ताकत है।"],
        "attendance": ["स्कूल की हाज़िरी मेरे पास नहीं है, वह क्लास टीचर बताएँगे।"],
        "behaviour": ["व्यवहार, दोस्त या सेहत की जानकारी मेरे पास नहीं है। इसके लिए स्कूल में क्लास टीचर से मिलिए।"],
        "marks": ["परीक्षा के नंबर मेरे पास नहीं हैं, वह स्कूल से मिलेंगे। चाहें तो मैं बताऊँ कि वह क्या सीख रही है।".replace("रही", g("रहा", "रही"))],
        "compare": [f"मैं बच्चों की आपस में तुलना नहीं करता। हर बच्चा अपनी रफ़्तार से सीखता है, {n} भी।"],
        "other_subject": ["अभी मेरे पास सिर्फ़ गणित और विज्ञान की जानकारी है। बाकी विषय के लिए स्कूल की टीचर से पूछिए।"],
        "money": ["रिले कभी पैसे, OTP या बैंक की जानकारी नहीं माँगता। फीस के लिए सीधे स्कूल के दफ़्तर जाइए।"],
        "offtopic": [f"मैं सिर्फ़ {n} की पढ़ाई की बात कर सकता हूँ।"],
        "who": [f"मैं रिले हूँ, {n} के स्कूल की पढ़ाई का सहायक। {n} की पढ़ाई के बारे में कुछ भी पूछिए।"],
    }
    # No chart for a home worry: the parent asked to be heard, not shown something.
    return out([_beat(line) for line in gentle[intent]]) if intent in gentle else None
