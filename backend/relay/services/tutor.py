"""How the lesson sounds like one teacher talking to one child: a greeting, a short revision, bridges between
questions, and a reply when the child says something that is not an answer.

Questions, explanations and marking stay with the lesson rules. The model only handles side talk.
"""
import re

from ..providers import chat
from . import history

# (say this, keywords that count as right) for one idea from earlier days, per subject
REVISION = {
    "math": ("आधा और दो चौथाई बराबर हैं", "आधी रोटी और दो चौथाई रोटी, इनमें कौन ज़्यादा है?",
             ["बराबर", "एक जैसी", "दोनों", "same"], "दोनों बराबर", ["आधी रोटी ज़्यादा", "दो चौथाई ज़्यादा"]),
    "sci": ("पत्तों का हरा रंग धूप पकड़ता है", "पत्ते का हरा रंग क्या काम करता है?",
            ["धूप", "रोशनी", "सूरज"], "धूप पकड़ता है", ["पानी पीता है", "सिर्फ़ सुंदर दिखता है"]),
}
NEXT = ("चलो {n}, अगला सवाल।", "अच्छा {n}, अब ज़रा ध्यान से।", "बढ़िया, अब यह बताओ।", "ठीक है {n}, एक कदम और।")


def greeting(name: str, girl: bool, subject: str, topics: dict[str, str], second: bool) -> list[str]:
    """The first things the teacher says: today's plan, or the step from one subject to the next."""
    word = {"math": "गणित", "sci": "विज्ञान"}
    if second:
        return [f"शाबाश {name}! पहला विषय पूरा हुआ।", f"अब {word[subject]}: {topics[subject]}। इसमें पाँच सवाल हैं।"]
    first, then = subject, "math" if subject == "sci" else "sci"
    return [f"नमस्ते {name}! तुम आ {'गईं' if girl else 'गए'}, बहुत अच्छा लगा।",
            f"आज हमें दो विषय पढ़ने हैं। {word[first]} में {topics[first]}, और {word[then]} में {topics[then]}। कुल दस सवाल।",
            f"बीच में कुछ भी पूछना हो, तो बेझिझक पूछना। चलो, पहले {word[first]}।"]


def revision(subject: str) -> dict:
    idea, say, keys, right, wrong = REVISION[subject]
    return {"idea": idea, "say": say, "keys": keys, "right": right, "options": [right, *wrong]}


def from_teacher(sent: dict) -> dict:
    """The teacher's practice question, answerable by its telling words."""
    skip = {"वह", "है", "हैं", "नाम", "की", "के", "में", "और", "से", "एक", "लेते", "होता", "गैस", "नलियाँ", "पत्ते", "पत्ता"}
    keys = [w for w in re.split(r"[\s,()-]+", sent["a"]) if len(w) > 2 and w not in skip]
    return {"idea": sent["idea"], "say": sent["q"], "keys": keys or [sent["a"]], "right": sent["a"],
            "options": [sent["a"], "पता नहीं"]}


def revision_reply(item: dict, said: str, name: str) -> tuple[bool, str]:
    ok = said == item["right"] or (said not in item["options"] and any(k in said.lower() for k in item["keys"])
                                   and "ज़्यादा" not in said and ("नहीं" not in said or "नहीं" in item["right"]))
    if ok:
        return True, f"बिल्कुल सही {name}! तुम्हें यह याद है। अब आज की नई बात।"
    return False, f"कोई बात नहीं {name}। याद रखो: {item['idea']}। अब आज की बात शुरू करते हैं, इसमें यह फिर काम आएगा।"


def bridge(feedback: dict, turn: int, name: str, said: str) -> dict:
    """Say the child's name and their own words back, so the reply is clearly to them."""
    frames = [dict(f) for f in feedback["frames"]]
    if not frames:
        return feedback
    if feedback["kind"] == "good":
        frames[0]["say"] = f"हाँ {name}! {frames[0]['say']}"
    elif feedback.get("chat") is None and said and "पता नहीं" not in said:
        frames[0]["say"] = f"अच्छा, तुमने कहा “{said[:40]}”। {frames[0]['say']}"
    elif "पता नहीं" in said:
        frames[0]["say"] = f"कोई बात नहीं {name}, पूछना अच्छी बात है। {frames[0]['say']}"
    return {**feedback, "frames": frames}


def next_line(turn: int, name: str) -> str:
    return NEXT[turn % len(NEXT)].format(n=name)


# Things children often say mid-lesson. A considered reply, the same every time; `g` picks the girl or boy form.
# Safety comes first in this list and never depends on a model.
SAID = (
    ("unsafe", ("मारा", "मारी", "मारे", "मार दिया", "मारते", "मारती", "मारता", "पीटा", "पीटते", "पिटाई", "चोट", "खून", "छूता", "छूते", "छुआ", "गंदा काम", "धमकी",
                "मरना", "मर जाऊ", "भाग जाऊ", "घर छोड़"),
     "{n}, तुमने बताया, यह अच्छा किया। इसमें तुम्हारी कोई गलती नहीं है। आज ही घर के किसी भरोसे वाले बड़े को या अपनी टीचर को ज़रूर बताओ। "
     "डर लगे तो एक शून्य नौ आठ पर फ़ोन करो, यह बच्चों की मदद का मुफ़्त नंबर है।"),
    ("sick", ("बुखार", "दर्द", "तबीयत", "बीमार", "उल्टी", "चक्कर"),
     "अरे {n}, तबीयत ठीक नहीं है तो अभी किसी बड़े को बताओ और आराम करो। पाठ यहीं रुका रहेगा।"),
    ("fear", ("डर लग", "घबरा", "मुश्किल", "कठिन", "नहीं होगा", "नहीं कर सक", "मुझसे नहीं"),
     "डर लगना आम बात है {n}, मुझे भी नई चीज़ पर लगता था। हम छोटे-छोटे कदम चलेंगे, और गलत जवाब भी चलेगा।"),
    ("answer", ("जवाब बता", "आप बता", "बता दो", "आप ही बता"),
     "बताऊँगा {n}, पर पहले तुम अंदाज़ा लगाओ। गलत भी हुआ तो हम साथ में ठीक करेंगे।"),
    ("mood", ("मन नहीं", "थक", "बोर", "नींद", "खेलने", "खेलना", "टीवी", "मोबाइल"),
     "समझता हूँ {n}, कभी मन नहीं करता। बस एक सवाल करके देखते हैं, छोटा सा।"),
    ("food", ("भूख", "प्यास", "पानी पी"),
     "ठीक है {n}, पानी पी लो या कुछ खा लो। तब तक मैं रुकता हूँ, फिर इसी सवाल से शुरू करेंगे।"),
    ("who", ("आप कौन", "तुम कौन", "आपका नाम"),
     "मैं रिले हूँ {n}, पढ़ाई में तुम्हारा साथी टीचर। मैं कंप्यूटर वाला सहायक हूँ, इंसान नहीं, पर तुम्हारी बात ध्यान से सुनता हूँ।"),
)


def saved_reply(said: str, name: str) -> tuple[str, str] | None:
    """(kind, reply) for common side talk, or None."""
    low = re.sub(r"(?:फूंक|फूँक|सीटी|छलांग|के)\s+मार\S*", " ", said.replace("़", ""))  # ordinary talk, not violence
    for kind, words, line in SAID:
        # A word must start where a word starts: "हमारा" (our) is not "मारा" (hit).
        if any(re.search(r"(?<![\u0900-\u097F])" + re.escape(w.replace("़", "")), low) for w in words):
            return kind, line.format(n=name)
    return None




DOUBT = """आप स्कूल के एक अच्छे टीचर (पुरुष) हैं और कक्षा {grade} के बच्चे के सवाल का आवाज़ में जवाब दे रहे हैं।
ठीक तीन छोटे वाक्य बोलिए: पहला सीधा और सही जवाब, दूसरा "जैसे" से शुरू होता घर का एक उदाहरण, तीसरा उदाहरण को जवाब से जोड़ता हुआ।
आसान बोलचाल की हिंदी, सिर्फ़ देवनागरी। बच्चे से "तुम" कहिए, क्रिया {gender} में। नाम, तारीफ़, नया सवाल या कोई और बात मत जोड़िए।
विज्ञान, गणित या किसी भी पढ़ाई के सवाल का जवाब ज़रूर दीजिए। सिर्फ़ खेल, फ़िल्म या पढ़ाई से बिल्कुल बाहर की बात पर एक वाक्य: “यह बात हम पाठ के बाद करेंगे।”"""

EXAMPLES = (
    ("पौधे को पानी क्यों चाहिए?", "पौधे को खाना बनाने और ताज़ा रहने के लिए पानी चाहिए। जैसे आटा गूँधने के लिए पानी डालते हैं, वरना रोटी नहीं बनती। "
                                    "वैसे ही पानी के बिना पत्ते की रसोई रुक जाती है।"),
    ("व्हाट इज़ नाइट्रोजन", "नाइट्रोजन हवा में सबसे ज़्यादा पाई जाने वाली गैस है। जैसे गुब्बारे में हवा भरी होती है पर दिखती नहीं, वैसे ही यह हमारे चारों ओर है। "
                           "यह दिखती नहीं, फिर भी हर साँस में हमारे साथ रहती है।"),
    ("क्रिकेट में कौन जीता?", "यह बात हम पाठ के बाद करेंगे।"),
)
# Sentences where the model drifts away from answering. They are cut out.
DRIFT = ("टीचर से", "पढाई की बात", "पक्का नहीं", "तुम्हारी बारी", "अब चलो", "चलो अब", "प्यारी", "प्यारे", "सवाल पूछा", "अच्छा सवाल", "?")


def explain(said: str, topic: str, grade: int, girl: bool, names: tuple[str, str], secret: str) -> str | None:
    """The teacher's answer to the child's own question. None means use the saved example."""
    if any(x in said.replace("़", "").lower() for x in ("क्रिकेट", "फिल्म", "गाना", "कार्टून", "टीवी", "cricket", "movie")):
        return "यह बात हम पाठ के बाद करेंगे।"
    clean = hide(said, names, "मैं")[:300]
    messages = [{"role": "system", "content": DOUBT.format(grade=grade, gender="स्त्रीलिंग" if girl else "पुल्लिंग")}]
    for question, reply in EXAMPLES:
        messages += [{"role": "user", "content": question}, {"role": "assistant", "content": reply}]
    raw = chat.reply(messages + [{"role": "user", "content": f"(पाठ: {topic}) {clean}"}], max_tokens=220, model=chat.BETTER)
    if not raw:
        return None
    text = " ".join(re.sub(r"[*#_`<>]", "", raw.split("<")[0]).split())
    # Whole sentences only, so a reply that ran out of room ends cleanly.
    kept = [x.strip() for x in re.findall(r"[^।?!]+[।?!]", text) if not any(d in x.replace("़", "") for d in DRIFT)]
    line = " ".join(kept[:4])
    gives_away = len(secret) > 6 and secret in line and secret not in said
    if not line or len(line) > 480 or re.search(r"[A-Za-z]{3,}", line) or gives_away:
        return None
    return line


PERSONA = """आप एक प्यारे, धैर्य वाले स्कूल टीचर (पुरुष) हैं। कक्षा {grade} के एक बच्चे से घर पर आवाज़ में बात कर रहे हैं।
बच्चे को "{alias}" कहिए। विषय: {topic}। अभी आपने यह सवाल पूछा है: "{question}"
बच्चे ने जवाब देने की जगह कुछ और कहा है।

अच्छे टीचर की तरह:
- पहले वाक्य में बच्चे की बात का सीधा, अपनापन वाला जवाब।
- दूसरा वाक्य हमेशा अभी के सवाल पर लौटाता है, जैसे: "अच्छा, अब इसे साथ में सोचते हैं।" सवाल दोहराना नहीं, वह अलग से पूछा जाएगा।
- सिर्फ़ दो छोटे वाक्य, बोलचाल की आसान हिंदी, सिर्फ़ देवनागरी। बच्चे के लिए क्रिया {gender} में रखिए।
- सवाल को छोड़ने, बाद में करने, आराम करने या खेलने को कभी मत कहिए।

कभी नहीं:
- सवाल का जवाब या उसका इशारा मत बताइए।
- डाँटना, तुलना, नंबर नहीं।
- निजी जानकारी, पता, फ़ोन, पैसे मत पूछिए। कोई राज़ रखने को मत कहिए।
- चोट, मार, डरावनी या असुरक्षित बात हो, तो कहिए कि अभी घर के किसी बड़े को या टीचर को बताओ।"""


def hide(text: str, names: tuple[str, ...], alias: str = "बच्चा") -> str:
    """The child's name, in either script, never goes to the model."""
    found = "|".join(re.escape(x) for x in names)
    return re.sub(rf"(?<![A-Za-z\u0900-\u097F])({found})(?![A-Za-z\u0900-\u097F])", alias, text, flags=re.IGNORECASE)


def side_talk(said: str, question: str, topic: str, grade: int, girl: bool, names: tuple[str, str], secrets: list[str]) -> str | None:
    """The teacher's reply to talk that is not an answer. None means use the saved line."""
    alias = "बेटी" if girl else "बेटा"
    clean = hide(said, names, alias)
    raw = chat.reply([{"role": "system", "content": PERSONA.format(grade=grade, alias=alias, topic=topic, question=question,
                                                              gender="स्त्रीलिंग" if girl else "पुल्लिंग")},
                      {"role": "user", "content": clean[:300]}], max_tokens=120, model=chat.BETTER)
    if not raw:
        return None
    line = " ".join(re.sub(r"[*#_`<>]", "", raw.split("<")[0]).split())
    if not line or len(line) > 200 or any(x in line for x in ("छोड़", "बाद में", "आराम कर")) or re.search(r"[A-Za-z]{2,}|\d", line) or any(x in line for x in secrets):
        return None
    return line.replace(alias, names[1])
