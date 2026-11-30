import math

import pytest
from test_data import client  # noqa: F401  (fixture)
from test_student_api import play, teach

from relay import config
from relay.engines import chooser, run
from relay.engines.curriculum import Curriculum

CUR = Curriculum.from_files(config.SEED_DIR)
C = [f"sci7.ch10.c{n}" for n in range(1, 11)]


def test_formulas():
    assert chooser.chance(0.5, -0.8) == pytest.approx(1 / (1 + math.exp(-1.3)))
    assert chooser.fit(0.78) == 1
    assert chooser.fit(chooser.chance(0.5, -0.8)) > 0.99
    assert chooser.fit(chooser.chance(0.5, 0.2)) < 0.02
    assert [round(chooser.item_step(n), 3) for n in (0, 20, 100)] == [0.4, 0.2, 0.067]


def test_picks_the_question_closest_to_78_percent():
    state = chooser.start(CUR, {C[0]: 0}, {})
    # skill -0.5: rung 1 is a 73% question, rung 2 only 50%.
    assert run.current(CUR, state)["rung"] == 1
    assert state["pick"]["top"][0]["p"] == 0.73


def test_right_raises_skill_and_wrong_lowers_it():
    state = chooser.start(CUR, {C[0]: 2, C[1]: 2}, {})
    cid = run.current(CUR, state)["concept_id"]
    before = state["skill"][cid]
    right = chooser.answer(CUR, state, "x", True)
    wrong = chooser.answer(CUR, state, "x", False)
    # "x" counts as English, so a right answer is scored at once.
    assert right["skill"][cid] > before > wrong["skill"][cid]
    assert wrong["last"]["story"] == CUR.bank[cid]["story_hi"]


def test_hindi_gets_one_free_retry_that_changes_no_score():
    state = chooser.start(CUR, {C[0]: 0}, {})
    nudged = chooser.answer(CUR, state, "dhoop aur paani chahiye", True)
    assert nudged["asked"] == 0 and nudged["skill"] == state["skill"] and nudged["last"]["say_english"]
    assert run.current(CUR, nudged) == run.current(CUR, state)


@pytest.mark.parametrize("pattern", ["1", "0", "10", "001", "110"])
@pytest.mark.parametrize("today", [{C[0]: 0}, {C[1]: 2, C[2]: 3, C[3]: 0}, {c: 4 for c in C[:5]}])
def test_every_session_ends_without_repeating_a_question(pattern, today):
    state, seen = chooser.start(CUR, today, {C[9]: 1}), []
    for turn in range(40):
        if state["done"]:
            break
        question = run.current(CUR, state)
        seen.append((question["concept_id"], question["rung"]))
        state = chooser.answer(CUR, state, "x", pattern[turn % len(pattern)] == "1")
    assert state["done"] and state["asked"] <= run.MAX_QUESTIONS
    assert len(seen) == len(set(seen))
    assert all(r["misses"] <= 2 for r in state["results"].values())
    assert run.summary(CUR, state)["batons"] >= 0


def test_hand_played_sessions_use_the_score_and_the_guided_demo_does_not(client):
    teach(client)
    view, _ = play(client, "riya")
    assert view["run"]["pick"]["top"][0]["score"] is not None
    client.post("/api/demo/reset")
    for scene in range(6):
        client.post("/api/demo/scene", json={"scene": scene})
        client.post("/api/demo/play")
    guided = client.get("/api/student/riya/session").json()
    assert guided["state"] == "done" and guided["run"]["pick"] is None
