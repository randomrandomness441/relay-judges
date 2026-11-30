"""One agent for all three screens. The AI's choice is faked here; how well the real AI chooses is measured
separately against docs/test_cases.md. These tests check the controls, what each action does, and what is saved."""
import json

import pytest
from test_data import client  # noqa: F401  (fixture)

from relay.agent import brain
from relay.providers import chat


@pytest.fixture
def ai(monkeypatch):
    """Say what the AI should decide for the next sentences; `ai.text` is what it writes when asked to talk."""
    class Fake:
        next: dict = {"action": "unknown"}
        text = None
        seen: list = []

        def __call__(self, messages, max_tokens=300, **k):
            self.seen.append(messages)
            return json.dumps(self.next) if "Reply with JSON only" in messages[0]["content"] else self.text

    fake = Fake()
    fake.seen = []
    monkeypatch.setattr(chat, "reply", fake)
    monkeypatch.setattr(chat, "available", lambda: True)
    return fake


def post(client, role, who, said, **body):
    res = client.post(f"/api/agent/{role}/{who}", json={"said": said, **body})
    assert res.status_code == 200, res.text
    return res.json()


def teacher(client, said, context=None):
    return post(client, "teacher", "sharma", said, context=context or {})


def parent(client, said, **body):
    return post(client, "parent", "riya", said, **body)


# ---- controls never depend on the AI
@pytest.mark.parametrize("role,said,action", [
    *[(r, s, "stop") for r in ("teacher", "parent", "child") for s in ("रुको", "stop", "स्टॉप", "एक मिनट रुकिए सर", "बस करो", "चुप हो जाओ", "wait")],
    ("teacher", "close the app", "close"), ("teacher", "ऐप बंद करो", "close"), ("parent", "नहीं", "end"),
    ("parent", "बस, और कुछ नहीं", "end"), ("parent", "नहीं धन्यवाद", "end"), ("parent", "बंद करो", "end"), ("child", "बंद करो", "end"),
])
def test_stop_close_and_no_are_instant(role, said, action):
    assert brain.control(role, said) == action


@pytest.mark.parametrize("role,said", [
    ("child", "नहीं"), ("child", "पौधा रुक क्यों जाता है"), ("parent", "नहीं, वह पढ़ती ही नहीं"), ("teacher", "बस स्टॉप पर पढ़ाया"),
    ("parent", "पढ़ाई बंद करवा दें क्या"), ("child", "धूप बंद हो गई"),
])
def test_ordinary_sentences_are_not_controls(role, said):
    assert brain.control(role, said) is None


def test_an_unusable_ai_reply_is_admitted_not_guessed(client, monkeypatch):
    monkeypatch.setattr(chat, "reply", lambda *a, **k: "hmm")
    monkeypatch.setattr(chat, "available", lambda: True)  # a key is set; the reply is unusable
    assert "दिक्कत" in teacher(client, "कुछ भी")["say"]


# ---- teacher
def test_note_is_asked_for_then_saved_for_the_class_named(client, ai):
    ai.next = {"action": "start_note", "section": "7A"}
    first = teacher(client, "7A class, add this note")
    assert first["view"]["type"] == "record" and first["view"]["section"] == "7A"
    ai.next = {"action": "save_note", "content": "I have taught photosynthesis"}
    saved = teacher(client, "I have taught photosynthesis", first["context"])
    assert saved["view"]["type"] == "saved" and saved["view"]["section"] == "7A" and "संदेश" in saved["view"]["notice"]


def test_a_note_given_in_one_sentence_is_saved_even_if_the_ai_only_heard_a_start(client, ai):
    ai.next = {"action": "start_note", "section": "7B"}
    assert teacher(client, "add a note for 7B that we did photosynthesis today")["view"]["type"] == "saved"


@pytest.mark.parametrize("action,view", [("show_class", "class"), ("show_weak", "weak"), ("show_today", "today"),
                                         ("show_reteach", "reteach"), ("draft_homework", "homework")])
def test_each_action_shows_its_view(client, ai, action, view):
    ai.next = {"action": action}
    assert teacher(client, "x")["view"]["type"] == view


def test_homework_goes_out_only_after_a_draft_and_reaches_the_child(client, ai):
    ai.next = {"action": "show_weak", "subject": "sci"}
    weak = teacher(client, "x")
    ai.next = {"action": "draft_homework"}
    draft = teacher(client, "x", weak["context"])
    ai.next = {"action": "send_homework"}
    sent = teacher(client, "x", draft["context"])
    assert sent["view"]["type"] == "sent"
    lesson = client.post("/api/lesson/riya/start?subject=sci&greet=true").json()
    assert any("टीचर ने" in f["say"] for f in lesson["slide"]["intro"])


# ---- parent
def test_parent_answers_come_from_saved_data_and_stay_kind(client, ai):
    for action in ("overall", "math", "science", "weak", "strength", "help", "homework", "time", "home_question"):
        ai.next = {"action": action}
        res = parent(client, "x")
        assert res["say"].endswith("और कुछ जानना है?") and res["source"] == "facts"
        assert not any(x in res["answer"] for x in ("कमज़ोर", "प्रतिशत", "गलत", "आप बताइए"))
    ai.next = {"action": "math"}
    assert "विज्ञान" not in parent(client, "x")["answer"]


def test_no_after_an_answer_ends_the_call(client, ai):
    ai.next = {"action": "overall"}
    first = parent(client, "मेरी बेटी कैसी है?")
    assert parent(client, "नहीं", last=first["say"])["action"] == "close"


def test_open_talk_hides_the_name_and_unknown_is_admitted(client, ai):
    ai.next, ai.text = {"action": "talk"}, "यह सुनकर अच्छा लगा।"
    res = parent(client, "रिया घर पर चित्र बनाती है")
    assert res["source"] == "ai" and "रिया" not in ai.seen[-1][-1]["content"]
    ai.next = {"action": "unknown"}
    assert "पता नहीं" in parent(client, "स्कूल की बस कब आती है")["answer"]


# ---- child, and what is saved from the lesson
def lesson_say(client, said, subject="sci"):
    return post(client, "child", "riya", said, subject=subject)


def spoken(res):
    return " ".join(f["say"] for f in res["lesson"]["feedback"]["frames"])


def live(client, ai, subject="sci"):
    ai.next = {"action": "show_class", "subject": subject}
    return teacher(client, "x")["view"]["data"]["today"]


def test_doubt_stop_and_resume_keep_the_place_and_everything_reaches_the_teacher(client, ai):
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    lesson_say(client, "खुद बनाता है")
    ai.next = {"action": "explain"}
    held = lesson_say(client, "मुझे समझ नहीं आया, उदाहरण से समझाइए")
    assert held["lesson"]["hold"] and "रसोई" in spoken(held) and held["lesson"]["slide"]["id"] == "air"
    assert lesson_say(client, "रुको")["action"] == "stop"
    ai.next = {"action": "resume"}
    assert lesson_say(client, "समझ गया")["lesson"]["slide"]["id"] == "air"
    lesson_say(client, "ऑक्सीजन")
    lesson_say(client, "कार्बन डाइऑक्साइड")
    row = live(client, ai)[0]
    assert (row["name"], row["answered"], row["total"], row["score"], row["doubts"]) == ("Riya Yadav", 2, 5, 75, 1)
    assert row["status"] == "in_progress" and row["hard"]
    assert lesson_say(client, "बंद करो")["action"] == "close"
    assert live(client, ai)[0]["status"] == "ended_early"


def test_a_finished_lesson_is_saved_as_completed(client, ai):
    client.post("/api/lesson/riya/start?subject=math&greet=true")
    for said in ("चौथाई", "डेढ़", "एक चौथाई", "हिस्से का हिस्सा", "एक बटा छह"):
        lesson_say(client, said, "math")
    row = live(client, ai, "math")[0]
    assert (row["answered"], row["score"], row["status"]) == (5, 100, "completed")


def test_the_ai_never_marks_by_itself(client, ai):
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    ai.next, ai.text = {"action": "answer", "option": 1}, "0"  # the strict second reading is unsure
    assert lesson_say(client, "हाइड्रोजन होगी शायद")["lesson"]["slide"]["id"] == "check"
    ai.text = "1"
    res = lesson_say(client, "मुझे लगता है पौधा अपने आप तैयार करता होगा")
    assert res["lesson"]["slide"]["id"] == "air"


def test_harm_gets_the_fixed_reply_and_flags_the_teacher(client, ai):
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    res = lesson_say(client, "पापा ने मुझे मारा")
    assert res["action"] == "unsafe" and "1098" in res["say"]
    row = live(client, ai)[0]
    assert row["flag"] and row["answered"] == 0


def test_drifting_sentences_are_cut_from_the_teachers_answer(monkeypatch):
    from relay.services import tutor

    reply = "मेरी प्यारी बेटी, अच्छा सवाल पूछा। पत्ते में हरा रंग होता है। जैसे हल्दी से सब्ज़ी पीली होती है। यह टीचर से पूछेंगे।"
    monkeypatch.setattr(chat, "reply", lambda *a, **k: reply)
    got = tutor.explain("पत्ता हरा क्यों होता है", "पत्ता", 7, True, ("Riya", "रिया"), "कार्बन डाइऑक्साइड")
    assert got == "पत्ते में हरा रंग होता है। जैसे हल्दी से सब्ज़ी पीली होती है।"
