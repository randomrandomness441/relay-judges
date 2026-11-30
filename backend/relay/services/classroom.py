"""The teacher's voice assistant: ask about the class or a child, and get that one view with a short spoken summary.

Everything comes from saved data. Nothing is shown unless asked. Homework is drafted first and sent only when the
teacher says so; it reaches the child's next lesson in this demo and nowhere else.
"""
import re
import unicodedata

from sqlmodel import Session, select

from .. import models as M
from ..engines import lesson as engine
from ..engines.curriculum import Curriculum
from ..errors import missing
from ..agent import repo
from ..providers import llm
from ..world import TODAY
from . import common, history, lesson, progress, teacher as notes

NAMES_HI = dict(pair.split(":") for pair in (
    "Riya:रिया Aman:अमन Pooja:पूजा Ravi:रवि Sana:सना Imran:इमरान Anjali:अंजलि Kavita:कविता Neha:नेहा Priya:प्रिया "
    "Sunita:सुनीता Rekha:रेखा Pinky:पिंकी Khushboo:खुशबू Nisha:निशा Shivani:शिवानी Roshni:रोशनी Mamta:ममता Sapna:सपना "
    "Jyoti:ज्योति Arti:आरती Komal:कोमल Seema:सीमा Divya:दिव्या Payal:पायल Shabnam:शबनम Rubina:रुबीना Gudiya:गुड़िया "
    "Muskan:मुस्कान Preeti:प्रीति Suman:सुमन Kajal:काजल Archana:अर्चना Meena:मीना Pallavi:पल्लवी Farheen:फरहीन "
    "Soni:सोनी Renu:रेनू Rahul:राहुल Vikas:विकास Sandeep:संदीप Deepak:दीपक Manoj:मनोज Ajay:अजय Vivek:विवेक Suraj:सूरज "
    "Pankaj:पंकज Arjun:अर्जुन Rohit:रोहित Sachin:सचिन Nitin:नितिन Faizan:फैज़ान Gaurav:गौरव Karan:करन Mohit:मोहित "
    "Ankit:अंकित Sumit:सुमित Prince:प्रिंस Aditya:आदित्य Shubham:शुभम Irfan:इरफान Alok:आलोक Dinesh:दिनेश Golu:गोलू "
    "Himanshu:हिमांशु Naveen:नवीन Salman:सलमान Rajesh:राजेश Vishal:विशाल Abhishek:अभिषेक").split())
ALSO = {"Riya": ("ria", "रीया", "रिआ"), "Aman": ("अमान",)}
SUBJECT_HI = {"sci": "विज्ञान", "math": "गणित"}

def _save_note(s: Session, cur: Curriculum, teacher_id: str, section: str, said: str, free: bool = False) -> tuple[str, dict]:
    """Save today's lesson note and say exactly what was saved. With `free`, a note that matches no textbook
    section is kept in the teacher's own words."""
    unclear = (f"मैंने सुना: “{said}”। कौन सा पाठ था, यह समझ नहीं आया, इसलिए अभी कुछ सेव नहीं हुआ। पाठ का नाम या पेज नंबर बोलिए।",
               {"type": "record", "heard": said})
    a = common.assignment(s, teacher_id, section)
    log = common.log_on(s, a.id)
    sent = log and (common.homework_for(s, log.id)[0] or None)
    if sent and sent.status != "draft":
        # Homework already went out for today's note, so add to the note and leave the homework as it is.
        parsed = llm.parse_log(cur, said, a.subject_id, section, notes.profile(s, teacher_id))
        if parsed["intent"] == "question_or_other" or not parsed["sections_covered"]:
            return _keep_words(s, a, log, section, said) if free and len(said.split()) >= 4 else unclear
        order = cur.leaf_sections(a.subject_id)
        log.sections_covered = sorted(set(log.sections_covered) | set(parsed["sections_covered"]), key=order.index)
        log.raw_transcript, log.status = f"{log.raw_transcript} {said}".strip(), "confirmed"
        s.add(log)
        s.flush()
    else:
        parsed = notes.parse_log(s, cur, teacher_id, section, said)
        if not parsed["understood"]:
            if not free or len(said.split()) < 4:
                return unclear
            return _keep_words(s, a, log, section, said)
        notes.confirm_log(s, cur, parsed["log_id"], None, None)
        log, _ = notes.get_log(s, parsed["log_id"])
    lessons = [f"{v['number']} {v['short']}" for v in (common.section_view(cur, x) for x in log.sections_covered)]
    what = "आज कक्षा नहीं हुई" if not lessons else ", ".join(lessons)
    notice = f"{section} के माता-पिता के लिए आज के होमवर्क का संदेश सेव हो गया।" if lessons else None
    if notice:
        told = {m.student_id for m in repo.inbox(s, "parent", [c.id for c in common.roster(s, section)]) if m.kind == "homework"}
        for c in common.roster(s, section):
            if c.id not in told:
                repo.send(s, c.id, "teacher", "parent", "homework", f"आज कक्षा में पढ़ाया: {what}। होमवर्क तैयार है।")
    return (f"सेव हो गया। {section} का आज का नोट: {what}।" + (f" {notice}" if notice else ""),
            {"type": "saved", "heard": said, "lessons": lessons, "pages": log.pages, "notice": notice})


def _keep_words(s: Session, a, log, section: str, said: str) -> tuple[str, dict]:
    log = log or M.TeachingLog(assignment_id=a.id, date=TODAY.isoformat())
    log.raw_transcript, log.status = f"{log.raw_transcript} {said}".strip(), "confirmed"
    s.add(log)
    return (f"सेव हो गया। {section} का आज का नोट आपके शब्दों में रखा है, किताब के किसी पाठ से नहीं जुड़ा।",
            {"type": "saved", "heard": said, "lessons": ["आपका नोट (किताब के पाठ से नहीं जुड़ा)"], "pages": None, "notice": None})


INTENTS = {"show_class": "class", "show_weak": "weak", "show_child": "child", "show_today": "today", "show_reteach": "reteach",
           "draft_homework": "homework", "send_homework": "send", "hide": "hide", "message_parent": "message",
           "show_messages": "messages"}
CAN = "मैं आज का नोट सेव कर सकता हूँ, कक्षा या किसी बच्चे की प्रगति दिखा सकता हूँ, अभ्यास भेज सकता हूँ, और माता-पिता को संदेश छोड़ सकता हूँ।"


def _section(said: str) -> str | None:
    found = re.search(r"(?:7|७|सात|seven|सेवन)\s*[-]?\s*(a|b|ए|बी)(?![A-Za-z])", said, re.IGNORECASE)
    return None if not found else "7A" if found.group(1).lower() in ("a", "ए") else "7B"


def _fold(text: str) -> str:
    return unicodedata.normalize("NFD", text.lower()).replace("़", "").replace("ँ", "ं")


def _child(said: str, roster: list[M.Student]) -> M.Student | None:
    low = _fold(said)
    for child in roster:
        first = child.name.split()[0]
        spellings = (first, NAMES_HI.get(first, first), *ALSO.get(first, ()))
        if any(re.search(rf"(?<![a-zऀ-ॿ]){re.escape(_fold(x))}(?![a-zऀ-ॿ])", low) for x in spellings):
            return child
    return None


def names_a_child(said: str) -> bool:
    low = _fold(said)
    spellings = [x for pair in NAMES_HI.items() for x in (*pair, *ALSO.get(pair[0], ()))]
    return any(re.search(rf"(?<![a-zऀ-ॿ]){re.escape(_fold(x))}(?![a-zऀ-ॿ])", low) for x in spellings)


def _hi(name: str) -> str:
    return NAMES_HI.get(name.split()[0], name.split()[0])


def _need_help(s: Session, section: str, subjects: list[str]) -> list[dict]:
    """Children flagged for help in any of these subjects, those struggling in both first."""
    found: dict[str, dict] = {}
    for key in subjects:
        for row in progress.class_week(s, section, key)["students"]:
            if row["flag"] == "help":
                child = found.setdefault(row["id"], {"id": row["id"], "name": row["name"], "tags": []})
                child["tags"].append({"subject": SUBJECT_HI[key], "average": row["average"], "reason": row["reason"]})
    return sorted(found.values(), key=lambda c: (-len(c["tags"]), min(t["average"] or 0 for t in c["tags"])))


def _draft(s: Session, ids: list[str], subject: str) -> list[dict]:
    """One practice set for each weakest idea, with the children it is for."""
    groups: dict[str, dict] = {}
    for student_id in ids:
        child = s.get(M.Student, student_id)
        idea = min(history.ideas(s, child, subject), key=lambda i: i["level"], default=None) if child else None
        if idea:
            group = groups.setdefault(idea["text"], {"idea": idea["text"], "q": idea["q"], "a": idea["a"], "ids": [], "names": [],
                                                     "concept": idea.get("id"),
                                                     "second": f"घर के किसी बड़े को अपने शब्दों में समझाओ: {idea['text']}"})
            group["ids"].append(student_id)
            group["names"].append(child.name)
    return sorted(groups.values(), key=lambda g: -len(g["ids"]))


def _send(s: Session, subject: str, groups: list[dict]) -> int:
    lesson._table(s)
    for group in groups:
        for student_id in group["ids"]:
            row = s.exec(select(M.LessonRun).where(M.LessonRun.student_id == student_id, M.LessonRun.date == TODAY.isoformat(),
                                                   M.LessonRun.subject == f"hw:{subject}")).first() or \
                M.LessonRun(student_id=student_id, date=TODAY.isoformat(), subject=f"hw:{subject}")
            row.state = {"v": 0, "idea": group["idea"], "q": group["q"], "a": group["a"], "concept": group.get("concept")}
            s.add(row)
    return sum(len(g["ids"]) for g in groups)


def act(s: Session, cur: Curriculum, teacher_id: str, said: str, got: dict, context: dict) -> dict:
    """Do the one thing the agent decided: save a note, show a view, or prepare and send homework."""
    teacher = s.get(M.Teacher, teacher_id)
    if teacher is None:
        raise missing("Teacher")
    own = "math" if teacher.subject_id == "maths" else "sci"
    named = got["subject"] if got["subject"] in SUBJECT_HI else None
    subject = named or context.get("subject") or own
    # A class named out loud always wins over the AI's reading of it.
    heard = got["section"].upper() if got["section"].upper() in ("7A", "7B") else None
    section = _section(said) or heard or context.get("section") or "7B"
    roster = common.roster(s, section)
    action, last = got["action"], context.get("view")
    child = next((c for c in roster if c.id == context.get("child")), None) if context.get("pick") else \
        _child(f"{got['name']} {said}", roster)
    if action == "show_child" and child is None:
        if got["name"]:  # a name that is not in this class: never answer about someone else
            return {"say": f"इस नाम का बच्चा {section} में नहीं मिला। पूरा नाम या सेक्शन बताइए।", "view": None,
                    "context": {**context, "child": None}}
        child = next((c for c in roster if c.id == context.get("child")), None)
    # A note is saved as soon as it names a lesson, however the request was worded.
    if action in ("start_note", "save_note"):
        say, view = _save_note(s, cur, teacher_id, section, got["content"] or said, free=action == "save_note")
        if view["type"] == "record" and action == "start_note":
            say, view = f"बोलिए, {section} में आज क्या पढ़ाया?", {"type": "record"}
        kept = {"subject": own, "section": section, "view": view["type"], "child": None, "ids": []}
        return {"say": say, "view": {**view, "section": section}, "context": kept}
    intent = "child" if context.get("pick") and child else INTENTS.get(action)
    if intent == "send" and last == "message":
        intent = "deliver"
    elif intent == "send" and last != "homework":
        intent = "homework"
    memory = {"subject": subject, "section": section, "view": intent, "child": context.get("child"),
              "ids": context.get("ids") or []}

    def reply(say: str, view: dict | None = None):
        return {"say": say, "view": view and {**view, "section": section}, "context": memory}

    word = SUBJECT_HI[subject]
    if intent == "message":
        text = (got["content"] or "").strip()
        if child is None:
            memory["view"] = None
            return reply("किस बच्चे के माता-पिता के लिए संदेश है? बच्चे का नाम और संदेश एक साथ बोलिए।")
        if not text:
            memory.update(view=None, child=child.id)
            return reply(f"{_hi(child.name)} के माता-पिता से क्या कहना है? नाम के साथ पूरा संदेश बोलिए।")
        memory.update(child=child.id, draft=text)
        return reply(f"{_hi(child.name)} के माता-पिता के लिए संदेश: “{text}”। सेव करने के लिए “भेज दो” बोलिए।",
                     {"type": "message", "name": child.name, "text": text, "sent": False})
    if intent == "deliver":
        target = next((c for c in roster if c.id == context.get("child")), None)
        if target is None or not context.get("draft"):
            return reply("पहले संदेश बोलिए।")
        repo.send(s, target.id, "teacher", "parent", "note", context["draft"])
        memory.update(view="sent_message", draft=None)
        return reply(f"सेव हो गया। {_hi(target.name)} के माता-पिता अगली कॉल पर सुन सकेंगे।",
                     {"type": "message", "name": target.name, "text": context["draft"], "sent": True})
    if intent == "messages":
        rows = repo.inbox(s, "teacher", [c.id for c in roster])
        names = {c.id: c.name for c in roster}
        items = [{"name": names[m.student_id], "from": m.sender, "text": m.text, "new": not m.heard} for m in rows[:8]]
        new = [m for m in rows if not m.heard]
        repo.heard(s, new)
        if not rows:
            return reply(f"{section} से अभी कोई संदेश नहीं है।")
        first = items[0]
        who = "माता-पिता" if first["from"] == "parent" else "बच्चे"
        return reply(f"{len(new)} नए संदेश हैं। ताज़ा संदेश {_hi(first['name'])} के {who} का: “{first['text']}”।",
                     {"type": "messages", "items": items})
    if intent == "hide":
        memory["view"] = None
        return reply("ठीक है।")
    if intent == "send":
        groups = _draft(s, memory["ids"], subject)
        if not groups:
            return reply("पहले होमवर्क तैयार करवाइए।")
        count = _send(s, subject, groups)
        memory["view"] = "sent"
        return reply(f"भेज दिया। {count} बच्चों के अगले {word} पाठ में यह अभ्यास सबसे पहले आएगा।",
                     {"type": "sent", "subject": word, "count": count})
    if intent == "child" and child:
        data = progress.child_week(s, child.id, subject)
        memory.update(child=child.id, ids=[child.id])
        moved = data["change"]
        trend = f"{moved} अंक का सुधार" if moved > 0 else f"{-moved} अंक की गिरावट" if moved < 0 else "कोई बड़ा बदलाव नहीं"
        live = next((r for r in repo.today(s, [child], subject)), None)
        data = {**data, "today": live}
        return reply(f"{_hi(child.name)}, {word}: {data['of']} में से {data['done']} दिन होमवर्क, औसत समझ {data['average'] or 0} "
                     f"प्रतिशत, और {trend}। {data['action']}", {"type": "child", "subject": word, "data": data})
    if intent == "weak":
        subjects = [named] if named else ["sci", "math"]
        children = _need_help(s, section, subjects)
        memory.update(ids=[c["id"] for c in children], subject=named or own)
        both = [c for c in children if len(c["tags"]) > 1]
        if named:
            line = f"{section} में {SUBJECT_HI[named]} में {len(children)} बच्चों को मदद चाहिए।"
        else:
            line = f"{section} में {len(children)} बच्चों को मदद चाहिए। {len(both)} बच्चे दोनों विषयों में हैं"
            line += f", जैसे {', '.join(_hi(c['name']) for c in both[:3])}।" if both else "।"
        return reply(line + " इनके लिए होमवर्क तैयार करूँ?",
                     {"type": "weak", "subject": SUBJECT_HI[named] if named else "दोनों विषय", "children": children})
    if intent == "homework":
        if child:
            ids = [child.id]
        else:
            flagged = [c["id"] for c in _need_help(s, section, [subject])]
            ids = [i for i in memory["ids"] if i in flagged] or flagged
        groups = _draft(s, ids, subject)
        memory.update(ids=ids)
        if not groups:
            return reply("इस विषय में अभी किसी के लिए अलग अभ्यास की ज़रूरत नहीं दिखी।")
        return reply(f"{word} में {len(ids)} बच्चों के लिए {len(groups)} तरह का अभ्यास तैयार है। देख लीजिए। "
                     "भेजने के लिए “भेज दो” बोलिए।", {"type": "homework", "subject": word, "groups": groups})
    if intent == "reteach":
        data = progress.class_week(s, section, subject)
        weakest = data["concepts"][:3]
        memory["ids"] = []
        return reply(f"{word} में सबसे पहले यह दोबारा पढ़ाइए: {weakest[0]['text']}। यह सिर्फ़ {weakest[0]['secure']} प्रतिशत बच्चों को पक्का है।",
                     {"type": "reteach", "subject": word, "concepts": weakest})
    if intent == "today":
        summary = lesson.class_summary(s, cur, section, subject)
        if not any(c["id"] != "riya" for c in summary["children"]):
            summary = lesson.sample_class(s, cur, section, subject)  # classmates' answers are sample data
        line = f"नमूना डेटा के अनुसार आज {section} में {summary['total']} में से {summary['finished']} बच्चों ने {word} का पाठ पूरा किया।"
        if summary["ideas"]:
            line += f" सबसे ज़्यादा बच्चे यहाँ अटके: {summary['ideas'][0]['idea']}।"
        return reply(line, {"type": "today", "subject": word, "data": summary})
    if intent == "class":
        data = progress.class_week(s, section, subject)
        memory["ids"] = []
        live = repo.today(s, roster, subject)
        data = {**data, "today": live}
        extra = f" आज {len(live)} बच्चे का नया काम सेव हुआ है।" if live else ""
        if any(r["flag"] for r in live):
            extra += f" {_hi(next(r['name'] for r in live if r['flag']))} से अकेले में बात कीजिए।"
        return reply(extra.strip() + " " * bool(extra) + f"{section}, {word}, पिछला हफ्ता: होमवर्क {data['completion']} प्रतिशत पूरा, औसत समझ {data['average']} प्रतिशत। "
                     f"{data['counts']['help']} बच्चों को मदद चाहिए।", {"type": "class", "subject": word, "data": data})
    memory["view"] = last
    return reply(f"मैंने सुना: “{said}”। यह काम मैं अभी नहीं कर सकता। {CAN}")


def hello(s: Session, teacher_id: str) -> dict:
    teacher = s.get(M.Teacher, teacher_id)
    if teacher is None:
        raise missing("Teacher")
    return {"name": {"sharma": "शर्मा जी", "verma": "वर्मा जी"}.get(teacher_id, teacher.honorific)}
