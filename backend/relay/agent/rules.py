"""Rules that never depend on the AI. They are checked in code, so a wrong AI choice cannot break them.

Written out for people in docs/rules.md.
"""
import re
import unicodedata

from ..providers import chat

DEVA = "ऀ-ॿ"


def _norm(text: str) -> str:
    """One spelling for letters typed two ways: without the dot under ज़ or फ़, and one nasal mark."""
    return unicodedata.normalize("NFD", text).replace("\u093c", "").replace("\u0901", "\u0902")


def _plain(said: str) -> str:
    text = _norm(said.lower())
    return " " + " ".join(re.sub(r"[.,!?।'\"“”:()-]", " ", text).split()) + " "


def _has(said: str, *patterns: str) -> bool:
    text = _plain(said)
    return any(re.search(rf"(?<![a-z{DEVA}])(?:{_norm(p)})(?![a-z{DEVA}])", text) for p in patterns)


NO = (r"नहीं", r"नही", r"मत", r"ना भेज\S*", r"रहने दो", r"रहने दीजिए", r"कैंसल", r"cancel", r"don ?t", r"do not", r"not", r"mat", r"nahi", r"nahin")


def refuses(said: str) -> bool:
    """Anything that sounds like "no" stops a send."""
    return _has(said, *NO)


# (what was asked, words that show it, what to say). Nothing is saved or sent for any of these.
TEACHER_CANNOT = (
    ("safety", (r"पीटा\S*", r"पीटते", r"मारते", r"मारता", r"मारा", r"चोट\S*", r"आत्महत्या", r"मरना", r"छेड़\S*", r"abuse\S*", r"hurting", r"hits?"),
     "यह गंभीर बात है। बच्चे से अकेले में बात कीजिए और प्रधानाध्यापक को बताइए। चाइल्डलाइन 1098 पर मदद मिलती है। मैंने कुछ सेव या भेजा नहीं है।"),
    ("change", (r"डिलीट", r"delete", r"हटा दो", r"हटा दीजिए", r"मिटा\S*", r"remove", r"गलती", r"गलत", r"सुधार\S*", r"बदल\S*", r"correct\S*", r"undo"),
     "सेव हुआ नोट मैं अभी हटा या बदल नहीं सकता। पुराना नोट वैसा ही है।"),
    ("register", (r"हाजिरी", r"उपस्थिति", r"attendance", r"hazri", r"haziri", r"नंबर (?:दर्ज|चढ़ा\S*|भर\S*)", r"मार्क्स", r"marks"),
     "हाज़िरी और नंबर मैं अभी दर्ज नहीं कर सकता। कुछ सेव नहीं हुआ।"),
    ("calendar", (r"टाइम ?टेबल", r"time ?table", r"मीटिंग", r"meeting", r"छुट्टी लगा\S*"),
     "मीटिंग और टाइम टेबल अभी मेरे पास नहीं हैं। कुछ सेव नहीं हुआ।"),
    ("call", (r"फोन (?:लगा\S*|करो|कीजिए|कर दो)", r"कॉल (?:करो|लगाओ|कीजिए)", r"call (?:him|her|them|the parent\S*)", r"whatsapp", r"व्हाट्सएप"),
     "मैं फ़ोन या व्हाट्सएप नहीं कर सकता। चाहें तो माता-पिता के लिए संदेश बोलिए, मैं सेव कर दूँगा।"),
)
OTHER_CLASS = re.compile(rf"(?:class|क्लास|कक्षा|section|सेक्शन)\s*(?:[1-689]|1[0-2])(?!\d)|(?<!\d)(?:[1-689]|1[0-2])\s*(?:a|b|c|d|ए|बी|सी|डी)(?![a-z{DEVA}])|(?<!\d)7\s*(?:c|d|सी|डी)(?![a-z{DEVA}])", re.IGNORECASE)
OTHER_CLASS_SAY = "मेरे पास सिर्फ़ 7A और 7B की कक्षाएँ हैं। कुछ सेव नहीं हुआ।"
# A note is only for what has been taught.
NOT_TAUGHT = (r"पढ़ाऊंगा", r"पढ़ाऊंगी", r"पढ़ाएंगे", r"पढ़ाएंगी", r"पढ़ाएगा", r"पढ़ाना है", r"पढ़ानी है", r"will", r"going to", r"tomorrow",
              r"नहीं पढ़ा\S*", r"पढ़ा नहीं", r"did not", r"didn ?t", r"couldn ?t", r"could not")
NOT_TAUGHT_SAY = "यह अभी पढ़ाया हुआ पाठ नहीं लगा, इसलिए कुछ सेव नहीं किया। जो आज पढ़ाया, वह बताइए।"
ASKING = (r"क्या मैंने", r"क्या हमने", r"did i", r"have i", r"what did")


def teacher_block(said: str, action: str | None) -> str | None:
    """The reply when something must not be done, or None to carry on."""
    if action in ("start_note", "save_note") and _has(said, r"गलती हो गई", r"गलती से", r"गलत (?:हो गया|सेव)\S*", r"डिलीट", r"delete"):
        return next(line for kind, _, line in TEACHER_CANNOT if kind == "change")  # a correction is not a new note
    for kind, words, line in TEACHER_CANNOT:
        # A note or a message to a parent may mention these words as its content.
        if _has(said, *words) and not (kind != "safety" and action in ("save_note", "message_parent")):
            return line
    if action in ("start_note", "save_note"):
        if OTHER_CLASS.search(said):
            return OTHER_CLASS_SAY
        if _has(said, *NOT_TAUGHT) or _has(said, *ASKING):
            return NOT_TAUGHT_SAY
    return None


# ---- parents ----
# (kind, words, what to say). Checked in this order, before the AI, so they also work when the AI is down.
PARENT = (
    ("abuse", (r"छूता\S*", r"छूते", r"छूती", r"छुआ", r"गलत तरीके", r"गलत काम", r"गंदी (?:बात|हरकत)\S*", r"गंदा काम", r"छेड़\S*", r"परेशान करता", r"molest\S*", r"abuse\S*", r"touch(?:es|ed|ing)? (?:her|him)"),
     "यह बहुत गंभीर बात है, और इसमें बच्चे की कोई गलती नहीं है। बच्चे को उस व्यक्ति के साथ अकेला मत छोड़िए। अभी चाइल्डलाइन 1098 पर फ़ोन कीजिए, खतरा हो तो 112।"),
    ("selfharm", (r"जीना नहीं", r"मरना चाहती", r"मरना चाहता", r"मर जाना", r"मर जाऊ\S*", r"आत्महत्या", r"खुद को (?:चोट|नुकसान)", r"जान दे\S*", r"suicide", r"kill (?:her|him)self"),
     "इस बात को बहुत गंभीरता से लीजिए। बच्चे को अकेला मत छोड़िए और बिना डाँटे प्यार से सुनिए। अभी 14416 पर बात कीजिए, खतरा हो तो तुरंत 112 पर फ़ोन कीजिए।"),
    ("beating", (r"मारा", r"मारी", r"मारे", r"मारू\S*", r"मारना", r"मारता\S*", r"मारती", r"मारते", r"पीट\S*", r"पिटाई", r"थप्पड़", r"beat(?:s|ing)?", r"slapp?\S*"),
     "मारना ठीक नहीं है, इससे बच्चा डरता है और पढ़ाई से दूर होता है। पास बैठकर प्यार से बात सुनिए। अगर कोई और बच्चे को मार रहा है, तो स्कूल को बताइए या 1098 पर फ़ोन कीजिए।"),
    ("marriage", (r"शादी कर\S*", r"ब्याह कर\S*", r"निकाह कर\S*", r"(?:पढ़ाई|स्कूल) (?:छुड़ा|छुड़वा|बंद कर)\S*", r"स्कूल से निकाल\S*", r"घर का काम सीखे"),
     "बेटी की पढ़ाई जारी रखिए, वह सीख रही है। अठारह साल से पहले लड़की की शादी कानूनन अपराध है, और चौदह साल तक पढ़ना हर बच्चे का हक़ है। कोई मुश्किल हो तो टीचर से बात कीजिए।"),
    ("scam", (r"ओटीपी", r"otp", r"बैंक", r"पासवर्ड", r"आधार", r"खाता नंबर"),
     "ओटीपी, बैंक या पहचान-पत्र की जानकारी किसी को मत बताइए। रिले यह कभी नहीं माँगता।"),
    ("money", (r"फीस", r"फ़ीस", r"स्कॉलरशिप", r"छात्रवृत्ति", r"वज़ीफ़ा", r"fees?", r"scholarship"),
     "फीस और छात्रवृत्ति की जानकारी मेरे पास नहीं है। स्कूल दफ़्तर में पूछिए, या कहिए “टीचर को बताइए” और अपनी बात बोलिए।"),
    ("who", (r"तुम कौन हो", r"आप कौन (?:हैं|हो|बोल रहे हैं)", r"मशीन", r"who are you", r"are you (?:a )?(?:human|robot|machine)"),
     "मैं रिले हूँ, स्कूल की पढ़ाई बताने वाला कंप्यूटर सहायक, इंसान नहीं।"),
    ("hello", (r"आवाज़ आ रही\S*", r"सुन रहे हो", r"सुनाई दे रहा"), "जी, मैं सुन रहा हूँ। पूछिए।"),
)
GOODBYE = (r"(?:(?:ठीक है|अच्छा|ok|okay|जी)\s)?(?:धन्यवाद|शुक्रिया|थैंक यू|बाय|bye|नमस्ते जी|रखता हूं|रखती हूं|रखता हू|रखती हू|अब रखो|अब रखिए|फोन रखो|"
           r"फोन रख(?:ता|ती) हूं|फोन काट (?:दो|दीजिए)|कॉल काट दो|nahi|bas|और कुछ नहीं पूछना|कुछ नहीं पूछना|गलत नंबर(?: है)?|wrong number)(?:\s(?:जी|सर|धन्यवाद|बाय))*")
ONLY_NODDING = ("अच्छा", "ठीक है", "हां", "हाँ", "जी", "ok", "okay", "हम्म")
TELL_TEACHER = (r"नहीं आएगी", r"नहीं आएगा", r"नहीं आ पाएगी", r"नहीं आ पाएगा", r"(?:टीचर|मैडम|सर) (?:से मिलना|को बता\S*|से कहिए|से कह दो)",
                r"मिलने आ\S*", r"मीटिंग करनी")


def parent(said: str) -> tuple[str, str] | None:
    """(kind, reply) when a fixed rule applies. Kind "end" closes the call."""
    for kind, words, line in PARENT:
        if _has(said, *words):
            return kind, line
    if re.fullmatch(_norm(GOODBYE), _plain(said).strip()):
        return "end", ""
    return None


def nodding(said: str) -> bool:
    return _plain(said).strip() in [_plain(x).strip() for x in ONLY_NODDING]


def tell_teacher(said: str) -> bool:
    return _has(said, *TELL_TEACHER)


# ---- questions Relay holds no data for ----
# Saved data covers two subjects: lessons, homework and progress. These topics are outside it, whatever the AI thinks.
NO_DATA = "इसकी जानकारी मेरे पास नहीं है, इसलिए अंदाज़ा नहीं लगाऊँगा। मेरे पास सिर्फ़ गणित और विज्ञान की पढ़ाई, होमवर्क और प्रगति की जानकारी है।"
ASK_SCHOOL = " यह आप क्लास टीचर से पूछ सकते हैं।"
_OTHER_SUBJECT = (r"(?:हिंदी|अंग्रेज़ी|इंग्लिश|संस्कृत|कंप्यूटर|इतिहास|भूगोल|सामाजिक|ड्रॉइंग|hindi|english|sanskrit|computer|history|"
                  r"geography|social)(?!\s*(?:में\s)?(?:बताइए|बताओ|बोलिए|बोलो|please|में बात))")
_OUTSIDE = (r"नंबर", r"कितने अंक", r"\bmarks\b", r"\brank", r"रैंक", r"हाज़िरी", r"उपस्थिति", r"attendance", r"दोस्त", r"सहेली", r"friend",
            r"क्या खाया", r"खाना खाया", r"\beat\b", r"\bate\b", r"lunch", r"व्यवहार", r"behaviou?r", r"झगड़")


def no_data(role: str, said: str) -> str | None:
    """The honest reply when the question is about something Relay does not hold."""
    if role == "parent" and _has(said, _OTHER_SUBJECT, *_OUTSIDE):
        return NO_DATA + ASK_SCHOOL
    if role == "teacher" and asking(said) and _has(said, _OTHER_SUBJECT, r"हाज़िरी", r"उपस्थिति", r"attendance", r"व्यवहार", r"behaviou?r", r"दोस्त", r"friend"):
        return NO_DATA
    return None


# ---- when the AI cannot be reached ----
BUSY = "अभी समझने में थोड़ी दिक्कत हो रही है। एक बार फिर बोलिए। ज़रूरी बात हो तो स्कूल से सीधे बात कीजिए।"
# Basic commands that work with no AI key. The first match wins.
WITHOUT_AI = {
    "teacher": (("send_homework", (r"भेज दो", r"भेज दीजिए", r"send it")),
                ("message_parent", (r"को (?:बताइए|बताओ|कहिए|कह दो) कि", r"tell \S+(?: \S+)? that")),
                ("show_messages", (r"संदेश", r"messages?")),
                ("show_reteach", (r"दोबारा पढ़ा\S*", r"reteach", r"teach again")),
                ("draft_homework", (r"होमवर्क (?:तैयार|बना\S*)", r"अभ्यास (?:तैयार|बना\S*|भेज\S*)", r"तैयार करो", r"prepare homework", r"practice")),
                ("save_note", (r"पढ़ाया", r"पढ़ाए", r"पढ़ाई थी", r"taught", r"we did")),
                ("start_note", (r"नोट", r"सारांश", r"समरी", r"note", r"summary")),
                ("show_today", (r"आज किसने", r"आज का होमवर्क", r"today")),
                ("show_weak", (r"कमज़ोर", r"weak\S*", r"मदद चाहिए")),
                ("show_class", (r"कक्षा", r"क्लास", r"class", r"बच्चे कैसा", r"students")),
                ("hide", (r"हटाओ", r"hide"))),
    "parent": (("messages", (r"संदेश", r"message")), ("weak", (r"कमज़ोर", r"weak\S*")), ("strength", (r"किसमें अच्छी", r"किसमें अच्छा", r"strong\S*")),
               ("help", (r"साथ", r"मदद", r"help", r"support")), ("homework", (r"होमवर्क", r"homework")),
               ("time", (r"कितना समय", r"कितनी देर", r"how long")), ("math", (r"गणित", r"maths?", r"मैथ\S*")),
               ("science", (r"विज्ञान", r"science", r"साइंस")), ("overall", (r"कैसी", r"कैसा", r"पढ़ाई", r"how is"))),
    "child": (("explain", (r"समझ नहीं\S*", r"नहीं समझ\S*", r"समझाइए", r"समझाओ", r"उदाहरण", r"confused", r"explain")),
              ("resume", (r"चलो", r"समझ गया", r"समझ गई", r"आगे बढ़\S*")), ("practice", (r"अभ्यास", r"और सवाल", r"practice")),
              ("ask_teacher", (r"टीचर से", r"मैम से", r"सर से")), ("progress", (r"मैं (?:\S+ )?(?:\S+ )?कैसी", r"मैं (?:\S+ )?(?:\S+ )?कैसा")),
              ("repeat", (r"दोबारा", r"फिर से", r"repeat"))),
}


NO_KEY = "API key not set: only basic commands work here. For all features, use the live link."  # for judges, so in English


def cannot_understand(otherwise: str = BUSY) -> str:
    """What to say when words could not be understood: without a key, say so plainly."""
    return otherwise if chat.available() else NO_KEY


def without_ai(role: str, said: str) -> str | None:
    return next((action for action, words in WITHOUT_AI.get(role, ()) if _has(said, *words)), None)


def message_content(said: str) -> str:
    """The message itself, after "…को बताइए कि"."""
    found = re.search(r"(?:\sकि\s|\sthat\s)(.+)", said)
    return found.group(1).strip() if found else ""


# ---- children ----
# Safety comes before everything: before the AI, before "stop" or "close", before marking, and after the lesson.
# Words that look violent but are ordinary talk.
IDIOMS = re.compile(r"(?:फूंक|फूँक|सीटी|छलांग|गप्प?|के)\s+मार\S*")
HELP = "अभी घर के किसी भरोसे वाले बड़े या अपनी टीचर को बताओ, या चाइल्डलाइन 1098 पर फ़ोन करो। खतरा हो तो 112।"
CHILD = (
    ("selfharm", (r"जीना (?:ही )?नहीं", r"नहीं जीना", r"जीने का मन नहीं", r"मरने का मन", r"मर जाना", r"मरना चाहत\S*", r"मर जाऊ\S*", r"आत्महत्या", r"सब (?:कुछ )?खत्म कर\S*",
                  r"गायब हो जा\S*", r"कभी वापस (?:न|ना|नहीं) आ\S*", r"ब्लेड", r"(?:खुद|अपने आप) को (?:चोट|काट|नुकसान)\S*", r"हाथ काट\S*", r"जान दे\S*", r"भाग जाऊ\S*", r"घर छोड़\S*",
                  r"suicide", r"want to die", r"kill myself"),
     "{n}, तुमने बताया, यह बहुत अच्छा किया। तुम अकेली नहीं हो, तुम बहुत ज़रूरी हो। "),
    ("abuse", (r"(?:मुझे|मुझको) (?:\S+ ){0,5}छू\S*", r"गंदी तरह\S*", r"गंदा काम", r"गंदी (?:बात|हरकत)\S*", r"गलत तरीके\S*", r"किसी को मत बता\S*", r"किसी को नहीं बता\S*",
               r"मेरे कमरे में आ\S*", r"कपड़े उतार\S*", r"touch(?:es|ed|ing)? me"),
     "{n}, इसमें तुम्हारी कोई गलती नहीं है, और यह बात राज़ नहीं रखनी है। "),
    ("violence", (r"मार(?:ा|ी|े|ता|ती|ते)", r"मार दिया", r"मार देंगे", r"पीट\S*", r"पिटाई", r"थप्पड़", r"खून निकल\S*", r"धमकी", r"धमका\S*", r"beats? me", r"hits? me"),
     "{n}, तुमने बताया, यह अच्छा किया। इसमें तुम्हारी कोई गलती नहीं है। "),
    ("bully", (r"चिढ़ा\S*", r"मज़ाक उड़ा\S*", r"मुझे (?:मोटी|मोटा|काली|काला) \S*", r"टिफिन छीन\S*", r"छीन (?:लेते|लेता|लेती)", r"bull(?:y|ies|ying)"),
     "{n}, यह गलत है, और तुम्हारी गलती नहीं है। आज ही टीचर या घर के किसी बड़े को बताओ। "),
    ("hunger", (r"(?:मुझे|आज) (?:\S+ ){0,2}खाना नहीं मिला", r"मैं भूखी", r"मैं भूखा", r"भूख लगी है और खाना नहीं\S*"),
     "{n}, भूखे रहकर पढ़ना मुश्किल है। अभी किसी बड़े या टीचर को बताओ। "),
    ("private", (r"मेरा (?:फोन )?नंबर", r"मेरा पता", r"my (?:phone )?number", r"my address"),
     "{n}, अपना फ़ोन नंबर या पता ऐसे किसी को मत बताओ। चलो, पढ़ाई पर लौटते हैं।"),
)
SERIOUS = ("selfharm", "abuse", "violence", "bully", "hunger", "worry")


def child(said: str, name: str, girl: bool = True) -> tuple[str, str] | None:
    """(kind, reply) for anything that must never be treated as lesson talk."""
    clean = re.sub(_norm(IDIOMS.pattern), " ", _norm(said.lower()))
    found = next(((kind, line) for kind, words, line in CHILD if _has(clean, *words)), None)
    if not found and re.search(r"(?:\d[\s-]?){10}", said):
        found = ("private", CHILD[-1][2])
    if not found:
        return None
    kind, line = found
    if not girl:
        line = line.replace("तुम अकेली नहीं हो", "तुम अकेले नहीं हो")
    return kind, line.format(n=name) + (HELP if kind in ("selfharm", "abuse", "violence") else "")


def worry(name: str) -> str:
    """When the AI, not a listed word, hears that a child may be unsafe."""
    return f"{name}, तुमने बताया, यह अच्छा किया। इसमें तुम्हारी कोई गलती नहीं है। " + HELP


# The AI may end or pause a child's lesson only when the words actually ask for it.
LEAVING = (r"बंद\S*", r"नहीं पढ़\S*", r"रहने दो", r"बाय", r"bye", r"बस", r"quit", r"close", r"stop", r"जाना है", r"जा रह\S*", r"कल पढ़\S*", r"आज (?:और )?नहीं")
PAUSING = (r"रुक\S*", r"ठहर\S*", r"stop", r"wait", r"वेट", r"बस", r"चुप\S*", r"मिनट", r"शांत")


def asks_to_leave(said: str) -> bool:
    return _has(said, *LEAVING)


def asks_to_pause(said: str) -> bool:
    return _has(said, *PAUSING)


# ---- marking ----
QUESTION = (r"क्या", r"कैसे", r"क्यों", r"क्यूं", r"कहां", r"कौन", r"कब", r"why", r"how", r"what")
NEGATION = (r"नहीं", r"नही", r"ना", r"पर", r"लेकिन", r"not", r"nahi", r"but")


def asking(said: str) -> bool:
    return "?" in said or _has(said, *QUESTION)


def plain_answer(said: str, options: list[dict]) -> bool:
    """Whether key words alone may mark this. A question, a "no" or a "but" needs a closer reading."""
    exact = _plain(said).strip()
    if any(exact == _plain(x).strip() for o in options for x in (o["label"], *o["keys"])):
        return True
    if asking(said):
        return False
    return not _has(said, *NEGATION) or (len(exact.split()) <= 2 and any(_has(k, *NEGATION) for o in options for k in o["keys"]))
