from test_data import client  # noqa: F401  (fixture)
from test_student_api import teach

from relay import config
from relay.engines import run, slides
from relay.engines.curriculum import Curriculum

CUR = Curriculum.from_files(config.SEED_DIR)
DRAWN = {"soil", "root", "stem", "leaf", "sun", "water", "co2", "o2", "bubbles", "glucose", "potato", "xylem",
         "phloem", "red_ink", "energy", "person"}
MARKS = {"sky", "ground", "leaf", "stem", "air_in", "air_out", "pores", "sun", "water", "co2", "o2", "bubbles",
         "glucose", "energy", "potato", "xylem", "phloem"}
FLOWS = {"light", "water_in", "water_up", "co2_in", "co2_out", "o2_in", "o2_out", "food_down", "breath"}


def test_every_concept_has_three_pictures_the_app_can_draw():
    pictures = slides.visuals()
    assert set(pictures["concepts"]) == set(CUR.bank)
    for stages in [*pictures["concepts"].values(), {"default": pictures["default"]}]:
        for picture in stages.values():
            assert set(picture["parts"]) <= DRAWN, picture
            assert set(picture.get("focus", [])) | set(picture.get("mystery", [])) <= MARKS, picture
            assert set(picture.get("flows", [])) <= FLOWS, picture
            assert picture.get("zoom") in (None, "blank", "chlorophyll", "stomata")
    assert all(set(v) == {"ask", "hint", "reveal"} for v in pictures["concepts"].values())


def test_every_question_makes_a_slide_for_each_outcome():
    for cid in CUR.bank:
        for rung in range(1, 5):
            item = CUR.bank[cid]["run"][f"r{rung}"]
            question = {"concept_id": cid, "rung": rung, "q": item["q"], "options": item.get("options")}
            outcomes = [None, {"concept_id": cid, "correct": True, "say_english": None},
                        {"concept_id": cid, "correct": False, "say_english": None, "story": "kahani"},
                        {"concept_id": cid, "correct": True, "say_english": "Say this."}]
            for last, first in zip(outcomes, ["ask", "correct", "fix", "say_english"]):
                slide = slides.run_slide(CUR, {"asked": 1, "last": last}, question, run.MAX_QUESTIONS)
                assert slide["purpose"] == first and slide["listen"] and slide["hint"]["text"]
                assert all(f["text"] and f["scene"]["parts"] for f in slide["frames"])


def test_choice_questions_are_read_aloud_and_written_without_options():
    item = CUR.bank["sci7.ch10.c1"]["run"]["r1"]
    spoken, written = slides.spoken_question({"q": item["q"], "options": item["options"]})
    assert "A)" not in written and "B. Only soil." in spoken


def test_slide_changes_after_every_answer_through_all_three_legs(client):
    teach(client)
    day = client.post("/api/session/start", json={"student_id": "riya"}).json()["day_id"]
    ids, legs = [], set()
    for _ in range(80):
        view = client.get("/api/student/riya/session").json()
        state, slide = view["state"], view["slide"]
        if state == "done":
            assert slide is None
            break
        assert slide and slide["id"] not in ids, slide
        ids.append(slide["id"])
        legs.add(state)
        assert bool(slide["listen"]) != slide["advance"]
        if slide["advance"]:
            client.post(f"/api/session/{day}/next")
        else:
            path = {"leg1": "call/{}/turn", "leg2": "homework/{}/answer", "leg3": "run/{}/answer"}[state]
            sample = view[{"leg1": "call", "leg2": "homework", "leg3": "run"}[state]]["sample"]
            client.post("/api/" + path.format(day), json={"answer": sample})
    assert view["state"] == "done" and legs == {"leg1", "leg2", "leg3"}
