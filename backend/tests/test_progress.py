"""The teacher's week view, built on seeded sample days."""
from test_data import client  # noqa: F401  (fixture)


def test_class_week_has_days_ideas_and_every_child(client):
    for subject, days in (("sci", 5), ("math", 4)):
        week = client.get(f"/api/relay-week/7B?subject={subject}").json()
        assert week["total"] == 30 and len(week["days"]) == days and week["sample"]
        assert sum(week["counts"].values()) == 30 and all(week["counts"].values())
        assert 0 < week["completion"] <= 100 and week["concepts"][0]["secure"] <= week["concepts"][-1]["secure"]
        assert week["students"][0]["flag"] == "help"
    assert client.get("/api/relay-week/7B?subject=history").status_code == 404


def test_one_child_matches_the_class_row(client):
    child = client.get("/api/relay-week-student/riya?subject=math").json()
    row = next(x for x in client.get("/api/relay-week/7B?subject=math").json()["students"] if x["id"] == "riya")
    assert (child["average"], child["done"], child["flag"]) == (row["average"], row["done"], row["flag"])
    assert child["change"] > 7 and child["ideas"][0]["level"] <= 1 and "एक तिहाई" in child["action"]
