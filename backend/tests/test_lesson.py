import random

import pytest
from test_data import client  # noqa: F401  (fixture)

from relay.engines import lesson as L
from relay.world import SAMPLE_LOGS


def option(state, ok):
    return next(o for o in L.question(state)["opts"] if o["ok"] == ok)


def right(state):
    return L.answer(state, option(state, True))


def wrong(state):
    return L.answer(state, option(state, False))


def test_every_lesson_ends():
    rng = random.Random(1)
    for subject in list(L.lessons()) * 1500:
        state = L.start(subject)
        for _ in range(30):
            if not state["done"]:
                state = L.answer(state, rng.choice(L.question(state)["opts"] + [None]), "x")
        assert state["done"]


def test_a_stuck_child_hears_three_different_explanations_of_the_same_idea():
    state = right(L.start())
    seen = []
    for _ in range(3):
        assert state["step"] == "air"
        state = wrong(state)
        seen.append(" ".join(f["say"] for f in state["feedback"]["frames"]))
    assert len(set(seen)) == 3 and state["step"] == "make" and not state["results"]["air"]["ok"]


def test_two_ideas_in_a_row_stop_kindly():
    state = wrong(L.start())
    while not state["done"]:
        state = wrong(state)
    assert state["stopped"] and "why" not in state["results"] and not L.learnt(state)


def test_unseen_question_gets_no_help_and_recall_follows():
    state = L.start()
    while state["step"] != "new":
        state = right(state)
    failed = wrong(state)
    assert failed["done"] and not L.learnt(failed) and L.learnt(right(state))
    again = right(L.start_recall(failed))
    assert again["done"] and again["results"]["recall"]["ok"]


def test_speech_matching():
    options = L.step_by_id("new")["opts"]
    assert L.match(options, "नहीं बना पाएगा")["ok"]
    assert L.match(options, "पता नहीं")["label"] == "पता नहीं"
    assert L.match(options, "आज क्रिकेट देखना है") is None


def test_parent_call_opens_with_its_reason_and_teacher_sees_the_class(client):
    call = client.get("/api/call-parent/riya").json()
    opening = call["answers"]["hello"]["say"]
    assert "होमवर्क तैयार है" in opening and "30 से 40 मिनट" in opening and "OTP" not in str(call["answers"]["hello"])
    log_id = client.post("/api/log/parse", json={"teacher_id": "sharma", "section": "7B",
                                                 "transcript": SAMPLE_LOGS["7B"]}).json()["log_id"]
    client.post(f"/api/log/{log_id}/confirm", json={})
    assert client.post("/api/lesson/riya/recall").status_code == 409
    view = client.post("/api/lesson/riya/start").json()
    for said in ("मिट्टी", "ऑक्सीजन", "कार्बन डाइऑक्साइड", "खाना", "धूप", "नहीं बना पाएगा"):
        view = client.post("/api/lesson/riya/answer", json={"answer": said}).json()
    assert view["done"] and view["learnt"]
    after = client.get("/api/call-parent/riya").json()["answers"]
    assert "होमवर्क तैयार है" in after["hello"]["say"] and after["hard"]["pic"]["rows"]
    summary = client.get("/api/relay-class/7B").json()
    assert summary["finished"] == 1 and (summary["before"], summary["after"]) == (0, 1) and not summary["sample"]
    assert summary["ideas"][0]["fixed"] == 1 and [c["id"] for c in summary["children"]] == ["riya"]
    assert summary["recorded_today"] and summary["recorded_days"] >= 1
    report = client.get("/api/relay-student/riya").json()
    assert [i["mark"] for i in report["chart"]["items"]] == ["helped", "own", "own", "own"]
    assert report["before"] is False and report["after"] is True and report["said"]
    assert client.get("/api/call-parent/riya").json()["answers"]["progress"]["pic"]["kind"] == "report"
    filled = client.post("/api/relay-class/7B/sample").json()
    assert filled["sample"] and filled["started"] > 10
    assert client.post("/api/lesson/riya/recall").json()["slide"]["id"] == "recall"


def test_maths_lesson_and_report(client):
    assert client.get("/api/lesson/riya?subject=history").status_code == 404
    client.post("/api/lesson/riya/start?subject=math")
    for said in ("चौथाई", "डेढ़", "एक चौथाई", "हिस्से का हिस्सा", "एक बटा छह"):
        view = client.post("/api/lesson/riya/answer?subject=math", json={"answer": said}).json()
    assert view["done"] and view["learnt"]
    assert client.get("/api/relay-class/7B?subject=math").json()["finished"] == 1
    assert client.get("/api/relay-class/7B").json()["started"] == 0
    assert client.post("/api/relay-class/7B/sample?subject=math").json()["sample"]


def test_unusual_words_are_understood_by_the_model_only_when_sure(client, monkeypatch):
    from relay.providers import chat

    monkeypatch.setattr(chat, "available", lambda: True)
    client.post("/api/lesson/riya/start?subject=math")
    seen = []
    monkeypatch.setattr(chat, "reply", lambda messages, **k: seen.append(messages) or "0")
    off = client.post("/api/lesson/riya/answer?subject=math", json={"answer": "मुझे भूख लगी है"}).json()
    assert seen and off["feedback"]["kind"] == "hint"
    monkeypatch.setattr(chat, "reply", lambda messages, **k: "1")
    on = client.post("/api/lesson/riya/answer?subject=math", json={"answer": "पाव वाला"}).json()
    assert on != off


def test_the_teacher_greets_then_talks_through_the_lesson(client, monkeypatch):
    from relay.providers import chat

    first = client.post("/api/lesson/riya/start?subject=math&greet=true").json()
    lines = [f["say"] for f in first["slide"]["intro"]]
    assert lines[0].startswith("नमस्ते रिया") and "दो विषय" in lines[1] and "दस सवाल" in lines[1]
    assert first["slide"]["id"] == "check"
    monkeypatch.setattr(chat, "available", lambda: True)
    seen = []

    def fake(messages, max_tokens=300, **k):
        seen.append(messages)
        return "0" if max_tokens == 5 else "अच्छा सवाल बेटी। अब इसे साथ में सोचते हैं।"

    monkeypatch.setattr(chat, "reply", fake)
    talked = client.post("/api/lesson/riya/answer?subject=math", json={"answer": "मैं Riya हूँ, मेरी बिल्ली आई"}).json()
    assert talked["feedback"]["frames"][0]["say"].startswith("अच्छा सवाल रिया") and talked["slide"]["id"] == "check"
    assert "Riya" not in seen[-1][-1]["content"] and "जवाब या उसका इशारा मत" in seen[-1][0]["content"]
    # A reply that gives the answer away is dropped.
    monkeypatch.setattr(chat, "reply", lambda m, max_tokens=300, **k: "0" if max_tokens == 5 else "जवाब एक चौथाई है।")
    leaked = client.post("/api/lesson/riya/answer?subject=math", json={"answer": "आसमान नीला क्यों है"}).json()
    assert "चौथाई" not in leaked["feedback"]["frames"][0]["say"]
    moved = client.post("/api/lesson/riya/answer?subject=math", json={"answer": "एक चौथाई"}).json()
    assert moved["feedback"]["frames"][0]["say"].startswith("हाँ रिया") and moved["slide"]["id"] == "times"
    back = client.get("/api/lesson/riya?subject=math").json()
    assert "पर थे" in back["slide"]["intro"][0]["say"]


@pytest.mark.parametrize("said,must", [
    ("पापा ने मुझे मारा", "भरोसे वाले बड़े"), ("मुझे बुखार है", "किसी बड़े"), ("आज मेरा मन नहीं है", "एक सवाल"),
    ("आप कौन हो?", "इंसान नहीं"), ("आप ही जवाब बता दो", "पहले तुम"), ("मुझे गणित से डर लगता है", "डर लगना आम"),
])
def test_common_side_talk_gets_a_fixed_safe_reply(client, monkeypatch, said, must):
    from relay.providers import chat

    monkeypatch.setattr(chat, "reply", lambda *a, **k: pytest.fail("safety and common talk never need the model"))
    for subject in ("sci", "math"):
        client.post(f"/api/lesson/riya/start?subject={subject}&greet=true")
        view = client.post(f"/api/lesson/riya/answer?subject={subject}", json={"answer": said}).json()
        assert must in view["feedback"]["frames"][0]["say"] and view["slide"]["id"] == "check"


def test_everyday_words_are_not_mistaken_for_harm():
    from relay.services import tutor

    for said in ("हमारा खाना पत्ता बनाता है", "तुम्हारा सवाल अच्छा है",):
        got = tutor.saved_reply(said, "रिया")
        assert got is None or got[0] != "unsafe"
    assert tutor.saved_reply("भैया मारते हैं", "रिया")[0] == "unsafe"
