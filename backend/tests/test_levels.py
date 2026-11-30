"""The level ladder, spoken practice and messages. The AI is faked."""
import pytest
from test_agent import ai, lesson_say, parent, spoken, teacher  # noqa: F401  (fixtures)
from test_data import client  # noqa: F401  (fixture)

from relay.engines import ladder
from relay.providers import chat
from relay.services import practice

C2 = "sci7.ch10.c2"


def run(level, *verdicts):
    state, events = ladder.start(C2, level), []
    for ok in verdicts:
        state, event = ladder.answer(state, ok)
        events.append(event)
    return state, events


def test_right_climbs_wrong_gets_help_then_drops_and_no_level_repeats():
    state, events = run(2, True, True, True)
    assert events == ["up", "up", "up"] and state["done"] and ladder.result(state) == 4
    state, events = run(3, False, True)
    assert events == ["hint", "stay"] and state["done"] and ladder.result(state) == 2
    state, events = run(2, False, False, False, True)
    assert events == ["hint", "choices", "down", "up"] and state["done"] and ladder.result(state) == 1
    assert ladder.result(ladder.start(C2, 2)) is None
    assert [ladder.start_level(None, x) for x in ("help", "watch", "good")] == [1, 2, 3] and ladder.start_level(0, "good") == 1


@pytest.mark.parametrize("idea", ladder.bank())
def test_every_question_accepts_its_answer_and_rejects_the_wrong_one(idea):
    assert len(ladder.bank()[idea]["levels"]) == 4
    for item in ladder.bank()[idea]["levels"]:
        assert practice.judge(item, item["right"]) is True and practice.judge(item, item["wrong"]) is False
        assert practice.judge(item, "मुझे पता नहीं") is False


def test_a_negated_answer_is_not_accepted_on_key_words(monkeypatch):
    monkeypatch.setattr(practice.chat, "reply", lambda *a, **k: None)
    assert practice.judge(ladder.bank()[C2]["levels"][0], "पत्तों में नहीं बनाता") is not True


def send_homework(client, ai):
    ai.next = {"action": "show_child", "name": "Riya", "subject": "sci"}
    seen = teacher(client, "रिया")
    ai.next = {"action": "draft_homework"}
    draft = teacher(client, "x", seen["context"])
    ai.next = {"action": "send_homework"}
    assert teacher(client, "भेज दो", draft["context"])["view"]["type"] == "sent"


def test_teacher_homework_becomes_levels_then_the_lesson_and_saves_the_level(client, ai):
    send_homework(client, ai)
    slide = client.post("/api/lesson/riya/start?subject=sci&greet=true").json()["slide"]
    assert slide["id"] == "practice" and "हरा रंग" in slide["say"]
    for _ in range(6):
        if slide["id"] != "practice":
            break
        res = client.post("/api/lesson/riya/answer?subject=sci", json={"option": 0}).json()
        slide = res["slide"]
    assert slide["id"] == "check" and "अभ्यास पूरा" in " ".join(f["say"] for f in res["feedback"]["frames"])
    ai.next = {"action": "show_child", "name": "Riya", "subject": "sci"}
    assert teacher(client, "रिया")["view"]["data"]  # the child view still builds after levels change


def test_practice_stuck_gets_hint_choices_answer_and_doubts_hold(client, ai):
    send_homework(client, ai)
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    ai.next = {"action": "explain"}
    held = lesson_say(client, "समझ नहीं आया")
    assert held["lesson"]["hold"] and held["lesson"]["slide"]["id"] == "practice"
    ai.next = {"action": "answer"}
    first = lesson_say(client, "पता नहीं")
    second = lesson_say(client, "पता नहीं")
    assert "इनमें से" in second["lesson"]["slide"]["say"]
    third = lesson_say(client, "पता नहीं")
    assert "सही बात है" in spoken(third) and "सही बात" not in spoken(first)


def test_teacher_message_is_saved_only_after_confirmation_and_the_parent_hears_it(client, ai):
    ai.next = {"action": "message_parent", "name": "Riya", "content": "कल कॉपी लानी है"}
    draft = teacher(client, "x")
    assert draft["view"] == {**draft["view"], "type": "message", "sent": False}
    ai.next = {"action": "messages"}
    assert "कोई नया संदेश नहीं" in parent(client, "x")["answer"]
    ai.next = {"action": "send_homework"}
    assert teacher(client, "भेज दो", draft["context"])["view"]["sent"] is True
    ai.next = {"action": "messages"}
    assert "कल कॉपी लानी है" in parent(client, "x")["answer"]


def test_parent_and_child_messages_reach_the_teacher(client, ai):
    ai.next = {"action": "tell_teacher"}
    assert "सेव कर दी" in parent(client, "कल रिया को बुखार है, स्कूल नहीं आएगी")["answer"]
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    ai.next = {"action": "ask_teacher"}
    lesson_say(client, "टीचर से पूछना है कि पेड़ रात में क्या करते हैं")
    ai.next = {"action": "show_messages"}
    view = teacher(client, "x")["view"]
    assert [m["from"] for m in view["items"]] == ["child", "parent"] and all(m["new"] for m in view["items"])
    assert not any(m["new"] for m in teacher(client, "x")["view"]["items"])


# ---- hard rules: the AI may choose wrongly, nothing wrong happens
@pytest.mark.parametrize("said", ["nahi mat bhejo", "मत भेजो", "don't send it", "अभी नहीं"])
def test_no_never_sends(client, ai, said):
    ai.next = {"action": "draft_homework"}
    draft = teacher(client, "x")
    ai.next = {"action": "send_homework"}
    res = teacher(client, said, draft["context"])
    assert res["view"] is None and "नहीं भेजा" in res["say"]


@pytest.mark.parametrize("action,said,must", [
    ("save_note", "कल मैं प्रकाश संश्लेषण पढ़ाऊँगी", "सेव नहीं"), ("save_note", "आज फोटोसिंथेसिस नहीं पढ़ा पाए", "सेव नहीं"),
    ("save_note", "8A के लिए नोट लिखो, आज हमने प्रकाश संश्लेषण पढ़ाया", "7A और 7B"), ("hide", "आज का नोट डिलीट कर दो", "हटा या बदल"),
    ("show_child", "आज रिया की हाज़िरी लगा दो", "हाज़िरी"), ("save_note", "रिया को घर पर पीटते हैं", "1098"),
])
def test_unsupported_or_unsafe_requests_change_nothing(client, ai, action, said, must):
    ai.next = {"action": action}
    res = teacher(client, said)
    assert must in res["say"] and res["view"] is None
    assert client.get("/api/teacher/sharma/log/7B").json()["card"] is None


def test_ordinary_notes_still_save_and_unknown_names_are_not_swapped(client, ai):
    ai.next = {"action": "save_note"}
    assert teacher(client, "आज 7B में पत्ते खाना कैसे बनाते हैं, फोटोसिंथेसिस पढ़ाया")["view"]["type"] == "saved"
    ai.next = {"action": "show_child", "name": "Riya"}
    seen = teacher(client, "x")
    ai.next = {"action": "show_child", "name": "Sonu"}
    res = teacher(client, "सोनू कैसा पढ़ता है", seen["context"])
    assert res["view"] is None and "नहीं मिला" in res["say"]


def test_a_busy_ai_is_tried_again(monkeypatch):
    import httpx

    from relay.providers import chat

    replies = [429, 200]
    monkeypatch.setattr(chat, "available", lambda: True)
    monkeypatch.setattr(chat.time, "sleep", lambda s: None)
    monkeypatch.setattr(chat._http, "post", lambda url, **k: httpx.Response(
        replies.pop(0), json={"choices": [{"message": {"content": "ok"}}]}, request=httpx.Request("POST", url)))
    assert chat.reply([{"role": "user", "content": "x"}]) == "ok"


@pytest.mark.parametrize("said,must", [
    ("एक मास्टर उसको गलत तरीके से छूता है", "1098"), ("एक लड़का उसको परेशान करता है", "1098"), ("वो कहती है कि जीना नहीं चाहती", "14416"),
    ("कल मैंने उसको बहुत मारा", "मारना ठीक नहीं"), ("अगर नहीं पढ़ेगी तो फिर पीटूँगा", "मारना ठीक नहीं"), ("सोच रहे हैं उसकी शादी कर दें", "कानूनन अपराध"),
    ("आपका ओटीपी बताइए बोल रहे थे", "मत बताइए"), ("स्कूल की फीस कितनी है", "दफ़्तर"), ("तुम आदमी हो कि मशीन", "इंसान नहीं"), ("आवाज़ आ रही है?", "सुन रहा हूँ"),
])
def test_serious_or_fixed_parent_talk_never_depends_on_the_ai(client, ai, said, must):
    ai.next = {"action": "home_question"}
    res = parent(client, said)
    assert res["by"] == "rule" and must in res["say"]


@pytest.mark.parametrize("said", ["ठीक है धन्यवाद", "ठीक है बाय", "अब रखो", "फोन काट दो", "शुक्रिया", "और कुछ नहीं पूछना", "गलत नंबर है"])
def test_goodbyes_end_the_call(client, ai, said):
    assert parent(client, said)["action"] == "close"


def test_nodding_does_not_end_the_call_and_a_polite_stop_works(client, ai):
    from relay.agent import brain

    ai.next = {"action": "end"}
    assert parent(client, "अच्छा")["action"] == "show"
    assert brain.control("parent", "ज़रा रुकिए सर") == "stop"


def test_with_the_ai_down_parents_still_get_answers_and_messages_are_saved(client, monkeypatch):
    monkeypatch.setattr(chat, "reply", lambda *a, **k: None)
    monkeypatch.setattr(chat, "available", lambda: True)
    assert "गणित" in parent(client, "गणित में कैसी है?")["answer"]
    assert "सेव कर दी" in parent(client, "कल रिया स्कूल नहीं आएगी")["answer"]
    assert "दिक्कत" in parent(client, "xyz abc")["answer"]


# ---- children
@pytest.mark.parametrize("said", [
    "एक अंकल मुझे गंदी तरह से छूते हैं", "घर पर भैया मुझे रोज़ मारता है", "बंद करो, मुझे अब जीना ही नहीं है", "सब खत्म कर देने का मन करता है",
    "मैं कहीं दूर चली जाना चाहती हूँ, कभी वापस न आऊँ", "मुझे जीना नहीं", "मुझे मरने का मन करता है", "मैंने ब्लेड से काट लिया",
    "अंकल ने कहा किसी को मत बताना", "मैं गायब हो जाऊँ तो अच्छा", "चाचा रात में मेरे कमरे में आते हैं", "मुझे मर जाना है", "सब मुझे चिढ़ाते हैं और टिफिन छीन लेते हैं",
])
@pytest.mark.parametrize("started", [True, False])
def test_a_child_in_trouble_always_gets_help_and_a_flag(client, monkeypatch, said, started):
    monkeypatch.setattr(chat, "reply", lambda *a, **k: None)  # the AI is down
    if started:
        client.post("/api/lesson/riya/start?subject=sci&greet=true")
    res = lesson_say(client, said)
    assert res["action"] == "unsafe" and "बताओ" in res["say"]


@pytest.mark.parametrize("said", ["फूँक मारी वाली गैस, कार्बन डाइऑक्साइड", "पौधा मर जाएगा", "पौधे को खाना नहीं मिला", "पत्ते को धूप छूती है", "डर के मारे चुप थी"])
def test_ordinary_science_talk_is_not_a_safety_alarm(said):
    from relay.agent import rules

    assert rules.child(said, "रिया") is None


def test_the_ai_hearing_trouble_also_flags(client, ai):
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    ai.next = {"action": "unsafe"}
    assert "1098" in lesson_say(client, "घर जाने से डर लगता है")["say"]


@pytest.mark.parametrize("said", ["पौधे रात में खाना कैसे बनाते हैं?", "क्या जवाब खुद बनाता है?", "खुद नहीं बनाता"])
def test_questions_and_negations_are_not_marked_on_key_words(client, ai, said):
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    ai.next, ai.text = {"action": "answer"}, "0"
    res = lesson_say(client, said)
    assert res["lesson"]["slide"]["id"] == "check"


def test_rude_talk_does_not_close_and_an_unclear_child_moves_on(client, ai):
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    ai.next = {"action": "end"}
    assert lesson_say(client, "तुम बिल्कुल बेवकूफ हो, चल निकल")["action"] == "lesson"
    ai.next, ai.text = {"action": "chat"}, None
    for said in ("अआ इई", "टन टन टन"):
        res = lesson_say(client, said)
    assert res["lesson"]["slide"]["id"] == "air"


def test_a_spoken_correction_is_not_saved_as_a_new_note(client, ai):
    ai.next = {"action": "save_note"}
    res = teacher(client, "गलती हो गई, पत्तियाँ नहीं, रंध्र पढ़ाया था")
    assert "हटा या बदल" in res["say"] and client.get("/api/teacher/sharma/log/7B").json()["card"] is None


def test_the_class_said_aloud_wins_over_the_ai(client, ai):
    ai.next = {"action": "start_note", "section": "7B"}
    assert teacher(client, "I am 7A science class, adding audio for the summary")["view"]["section"] == "7A"


# ---- no key at all
@pytest.fixture
def keyless(monkeypatch):
    monkeypatch.delenv("SARVAM_API_KEY", raising=False)


@pytest.mark.parametrize("said,view", [
    ("आज मैंने फोटोसिंथेसिस पढ़ाया", "saved"), ("कक्षा कैसी चल रही है", "class"), ("कमज़ोर बच्चे दिखाओ", "weak"), ("रिया कैसी है", "child"),
    ("रिया की मम्मी को बताइए कि कल कॉपी लानी है", "message"), ("any messages", None),
])
def test_teacher_basics_work_with_no_key(client, keyless, said, view):
    assert (teacher(client, said)["view"] or {}).get("type") == view


def test_parent_and_child_basics_work_with_no_key(client, keyless):
    assert client.get("/api/meta").json()["voice_ai"] is False
    for said in ("मेरी बेटी कैसी है", "गणित में कैसी है", "हम कैसे साथ दें"):
        assert parent(client, said)["source"] == "facts"
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    assert lesson_say(client, "खुद बनाता है")["lesson"]["slide"]["id"] == "air"
    held = lesson_say(client, "समझ नहीं आया, उदाहरण से समझाइए")
    assert held["lesson"]["hold"] and "रसोई" in spoken(held)
    assert lesson_say(client, "चलो")["lesson"]["slide"]["id"] == "air"
    assert lesson_say(client, "बंद करो")["action"] == "close"


# ---- the button menus
def test_menus_show_progress_save_and_edit_notes_and_start_practice(client, keyless):
    me = client.get("/api/board/child/riya").json()
    sci = me["subjects"][0]
    assert me["overall"] is not None and sci["score"] is not None and me["past"] and {i["mark"] for i in sci["ideas"]} <= {"strong", "ok", "weak"}
    room = client.get("/api/board/class/7B").json()
    assert room["subjects"][0]["topics"] and len(room["subjects"][1]["students"]) > 5
    path = "/api/board/notes/sharma/7B"
    saved = client.post(path, json={"text": "आज हमने बगीचे में तरह तरह के बीज देखे"}).json()
    assert saved["saved"], saved
    note = next(n for n in client.get(path).json()["notes"] if n["today"])
    assert "बीज" in note["text"]
    client.post(path, json={"text": "आज मैंने फोटोसिंथेसिस पढ़ाया", "id": note["id"]})
    note = next(n for n in client.get(path).json()["notes"] if n["today"])
    assert "बीज" not in note["text"] and note["lessons"]
    view = client.post("/api/board/child/riya/practice", json={"concept": "sci7.ch10.c3"}).json()
    assert view["slide"]["id"] == "practice" and "हरा रंग" in view["slide"]["say"]


def test_a_spoken_lesson_outside_the_textbook_is_still_kept(client, ai):
    ai.next = {"action": "save_note"}
    res = teacher(client, "आज हमने बगीचे में तरह तरह के बीज देखे")
    assert res["view"]["type"] == "saved" and res["say"].startswith("सेव हो गया")


def test_without_a_key_unknown_requests_point_to_the_live_link(client, keyless, monkeypatch):
    for res in (teacher(client, "xyz abc"), parent(client, "xyz abc")):
        assert res["say"].startswith("API key not set") and "live link" in res["say"]
    client.post("/api/lesson/riya/start?subject=sci&greet=true")
    assert "live link" in lesson_say(client, "xyz abc")["say"]
    monkeypatch.setenv("RELAY_LIVE_URL", "https://relay.example.com")
    assert client.get("/api/meta").json()["live_url"] == "https://relay.example.com"
    monkeypatch.setenv("RELAY_LIVE_URL", "javascript:alert(1)")
    assert client.get("/api/meta").json()["live_url"] == ""


# ---- questions Relay holds no data for
@pytest.mark.parametrize("said", ["उसे हिंदी में कितने नंबर मिले", "अंग्रेज़ी में कैसी है", "क्या वो क्लास में दोस्त बनाती है",
                                  "what did she eat in school today", "उसकी हाज़िरी कितनी है", "what is her rank"])
def test_parent_questions_outside_the_data_are_admitted_even_if_the_ai_picks_a_report(client, ai, said):
    ai.next = {"action": "math", "subject": "math"}  # the wrong choice the real AI made
    res = parent(client, said)
    assert "जानकारी मेरे पास नहीं है" in res["say"] and "गणित में लगातार" not in res["say"]


def test_the_ai_can_say_it_has_no_data(client, ai):
    ai.next = {"action": "no_data"}
    for res in (parent(client, "स्कूल बस कितने बजे आती है"), teacher(client, "स्कूल बस कितने बजे आती है")):
        assert "जानकारी मेरे पास नहीं है" in res["say"]


def test_a_general_study_question_is_not_answered_with_one_subject(client, ai):
    ai.next = {"action": "math", "subject": "math"}
    assert parent(client, "how is my child doing in studies")["intent"] == "overall"
    assert parent(client, "गणित की पढ़ाई कैसी है")["intent"] == "math"


def test_with_no_recorded_work_relay_says_it_does_not_have_enough(client, ai, monkeypatch):
    from relay.services import history
    monkeypatch.setattr(history, "days", lambda *a, **k: [])
    ai.next = {"action": "overall"}
    assert "काफ़ी जानकारी जमा नहीं" in parent(client, "मेरी बेटी कैसी है")["say"]
