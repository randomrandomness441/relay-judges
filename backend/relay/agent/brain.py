"""The one place that decides what a person means, for the teacher, the parent and the child.

    safety and plain controls ("stop", "close") are fixed, so they are instant and never fail
    everything else goes to the AI with the persona in teacher.md and what was just said
"""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

from ..providers import chat

ACTIONS = {
    "teacher": ("start_note", "save_note", "show_class", "show_weak", "show_child", "show_today", "show_reteach",
                "draft_homework", "send_homework", "message_parent", "show_messages", "hide", "stop", "close", "no_data", "unknown"),
    "parent": ("overall", "math", "science", "weak", "strength", "help", "homework", "time", "home_question", "talk",
               "repeat", "tell_teacher", "messages", "stop", "end", "no_data", "unknown"),
    "child": ("answer", "explain", "doubt", "ask", "other_subject", "progress", "resume", "repeat", "practice", "ask_teacher", "unsafe", "stop", "end", "chat"),
}
# Whole-sentence controls. Each pattern must cover everything that was said, so "बस स्टॉप" inside a sentence is not "stop".
_FILLER = r"(?:सर|मैम|रिले|जी|प्लीज|please|sir|जरा|अभी|ना|न)"  # polite words around a control
_STOP = r"(?:रुको|रुकिए|रुकिये|रुकें|रुक जाओ|रुक जाइए|ठहरो|ठहरिए|स्टॉप|स्टाप|स्टोप|stop|wait|वेट|बस करो|बस कीजिए|चुप|चुप हो जाओ|चुप रहो|एक मिनट|one minute|stop it|stop talking)"
_CLOSE = (r"(?:(?:(?:ऐप|एप|app|the app|द ऐप|इसे|कॉल)\s)?(?:बंद करो|बंद कर दो|बंद कीजिए|बंद करें|क्लोज करो|क्लोज|close(?: the app| it| app)?|"
          r"क्लोज द ऐप)(?:\s(?:ऐप|एप))?)")
_NO = (r"(?:(?:नहीं|नही|ना|no|नो|बस)(?:\s(?:नहीं|कुछ नहीं|और कुछ नहीं|धन्यवाद|थैंक यू|इतना ही|जी|thanks|thank you|nothing))*|"
       r"और कुछ नहीं|कुछ नहीं|धन्यवाद|थैंक यू|थैंक्यू|thank you|thanks|bye|बाय|अलविदा|nothing else)")


def _norm(text: str) -> str:
    """Speech is compared without the dot under letters like ज़, however it was typed."""
    return unicodedata.normalize("NFD", text.lower()).replace("\u093c", "")


def _plain(said: str) -> str:
    return " ".join(re.sub(r"[.,!?।'\"“”:-]", " ", _norm(said)).split())


def _whole(pattern: str, said: str) -> bool:
    pattern = _norm(pattern)
    whole = rf"(?:{_FILLER}\s)*(?:{pattern})(?:\s(?:{pattern}))*(?:\s{_FILLER})*"
    return re.fullmatch(whole, _plain(said)) is not None


def control(role: str, said: str) -> str | None:
    if _whole(_CLOSE, said):
        return "close" if role == "teacher" else "end"
    if _whole(_STOP, said):
        return "stop"
    if role == "parent" and _whole(_NO, said):
        return "end"
    return None


@lru_cache(maxsize=1)
def _sections() -> dict[str, str]:
    text = (Path(__file__).parent / "teacher.md").read_text(encoding="utf-8")
    head, *roles = re.split(r"^## ", text, flags=re.MULTILINE)
    return {block.split("\n", 1)[0].strip(): f"{head}## {block}" for block in roles}


def decide(role: str, said: str, situation: str) -> dict:
    """{"action", "subject", "section", "name", "content", "option", "by"}. "action" is always one the role allows."""
    empty = {"action": None, "subject": "", "section": "", "name": "", "content": "", "option": 0}
    fixed = control(role, said)
    if fixed:
        return {**empty, "action": fixed, "by": "control"}
    raw = chat.reply([{"role": "system", "content": _sections()[role]},
                      {"role": "user", "content": f"{situation}\nThey said: {said[:500]}"}], max_tokens=400, model=chat.FAST, temperature=0)
    found = re.search(r"\{.*?\}", raw or "", re.DOTALL)
    try:
        got = json.loads(found.group(0)) if found else {}
    except ValueError:
        got = {}
    if got.get("action") not in ACTIONS[role]:
        return {**empty, "action": None, "by": "unavailable"}
    clean = {k: str(got.get(k) or "") for k in ("subject", "section", "name", "content")}
    option = str(got.get("option") or "0")
    return {**empty, **clean, "action": got["action"], "option": int(option) if option.isdigit() else 0, "by": "ai"}
