from test_data import client  # noqa: F401  (fixture)
from test_student_api import play, teach


def test_report_says_only_what_is_saved(client):
    before = client.get("/api/app/riya/report").json()
    assert not before["ready"] and not before["taught"] and not before["good"] and not before["trouble"]
    teach(client)
    ready = client.get("/api/app/riya/report").json()
    assert ready["ready"] and ready["state"] == "not_started" and ready["taught"] and not ready["good"]
    play(client, "riya")
    done = client.get("/api/app/riya/report").json()
    assert done["state"] == "done" and done["good"] and done["trouble"] and done["done_days"] >= 1
    assert not {f["concept_id"] for f in done["good"]} & {f["concept_id"] for f in done["trouble"]}
    assert all(f["text"] and f["scene"]["parts"] for f in done["good"] + done["trouble"])
