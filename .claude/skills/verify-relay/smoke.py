#!/usr/bin/env python3
"""End-to-end check of a running Relay server, over HTTP only. Standard library, exit 1 on any failure.

    python3 smoke.py [base_url]      # default http://127.0.0.1:3000

Expects keyless mode. Each Client has its own cookie jar, so it only touches throwaway sandboxes.
"""
import json
import re
import sys
import urllib.error
import urllib.request
from http.cookiejar import CookieJar

BASE = (sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:3000").rstrip("/")
SCENARIOS = ("normal", "skipped", "no_homework", "struggling", "no_response", "untaught")
results: list[tuple[bool, str]] = []


class Client:
    def __init__(self):
        self.http = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CookieJar()))

    def raw(self, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(BASE + path, data=data, headers={"Content-Type": "application/json"})
        try:
            with self.http.open(req, timeout=30) as res:
                return res.status, res.read().decode()
        except urllib.error.HTTPError as error:
            return error.code, error.read().decode()

    def call(self, path, body=None):
        status, text = self.raw("/api" + path, body)
        if status != 200:
            raise AssertionError(f"{path} -> {status} {text[:200]}")
        return json.loads(text)

    def get(self, path):
        return self.call(path)

    def post(self, path, body=None):
        return self.call(path, body or {})


def check(name, ok, detail=""):
    results.append((bool(ok), name))
    print(f"{'PASS' if ok else 'FAIL'}  {name}" + (f"  [{detail}]" if detail else ""), flush=True)


def section(title, fn):
    print(f"\n== {title}")
    try:
        fn()
    except Exception as error:  # one broken flow must not hide the others
        check(f"{title}: flow completed", False, f"{type(error).__name__}: {error}")


def kinds(client, guardian):
    return [m["kind"] for m in client.get(f"/parent/{guardian}/thread")["messages"]]


def app_serves():
    c = Client()
    check("health", c.get("/health") == {"ok": True})
    status, html = c.raw("/")
    check("home page served", status == 200 and 'id="root"' in html)
    assets = re.findall(r'(?:src|href)="(/assets/[^"]+)"', html)
    check("JS and CSS assets load", assets and all(c.raw(a)[0] == 200 for a in assets), f"{len(assets)} assets")
    check("deep link falls back to the app", 'id="root"' in c.raw("/student/riya")[1])
    check("unknown API route is 404", c.raw("/api/nope")[0] == 404)
    meta = c.get("/meta")
    check("keyless mode", meta["ai_mode"] is False and meta["tts"] == "browser")
    check("2 teachers, 60 students", len(meta["teachers"]) == 2 and len(meta["students"]) == 60)


def manual_flow():
    """The same calls the screens make, without the guided demo."""
    c = Client()
    guardian = next(s["guardian_id"] for s in c.get("/meta")["students"] if s["id"] == "riya")
    check("teacher Today lists classes to log", c.get("/teacher/sharma/today")["left"] >= 1)
    check("child waits before homework is sent", c.get("/student/riya/today")["science"]["mode"] == "waiting")

    sample = c.get("/teacher/sharma/log/7B")["sample"]
    parsed = c.post("/log/parse", {"teacher_id": "sharma", "section": "7B", "transcript": sample})
    check("teaching log understood", parsed["understood"])
    card = c.get("/teacher/sharma/log/7B")["card"]
    numbers = [s["number"] for s in card["sections"]]
    check("log maps to 10.2.2 + 10.2.3, continues",
          numbers == ["10.2.2", "10.2.3"] and card["continuity"] == "continues", f"{numbers} {card['continuity']}")
    c.post(f"/log/{parsed['log_id']}/confirm")

    view = c.get(f"/log/{parsed['log_id']}/suggestions")
    chosen = [q["question_id"] for q in view["questions"] if q["selected"]]
    check("homework suggested, untaught questions hidden", chosen and view["hidden"], f"hidden {view['hidden']}")
    sent = c.post("/homework", {"log_id": parsed["log_id"], "question_ids": chosen,
                                "own": [view["sample_own"]], "send": True})
    check("homework sent", sent["status"] == "assigned", f"{sent['minutes']} min")

    c.post("/demo/clock", {"clock": "16:00"})
    check("parent gets 4 PM heads-up", "hw_heads_up" in kinds(c, guardian))

    day = c.post("/session/start", {"student_id": "riya"})["day_id"]
    c.post(f"/session/{day}/pause")
    check("pause saves progress", c.get("/student/riya/today")["science"]["paused"])
    c.post("/session/start", {"student_id": "riya"})

    seen, pct, steps = [], None, 0
    while steps < 60:
        steps += 1
        v = c.get("/student/riya/session")
        state = v["state"]
        if state not in seen:
            seen.append(state)
        if state == "done":
            break
        if state == "leg1":
            if v["call"]["done"]:
                pct = v["call"]["pct"]
                c.post(f"/session/{day}/next")
            else:
                c.post(f"/call/{day}/turn", {"answer": v["call"]["sample"]})
        elif state == "leg2":
            if v["homework"]["item"]["status"] == "done":
                c.post(f"/session/{day}/next")
            else:
                c.post(f"/homework/{day}/answer", {"answer": v["homework"]["sample"]})
        else:
            c.post(f"/run/{day}/answer", {"answer": v["run"]["sample"]})
    check("child goes through all three legs", seen == ["leg1", "leg2", "leg3", "done"], " > ".join(seen))
    check("Riya's understanding is 64%", pct == 64, f"{pct}%")
    result = c.get("/student/riya/session")["result"]
    check("result has batons and streak", result and result["batons"] > 0 and result["streak"] >= 6,
          result and f"{result['batons']} batons, streak {result['streak']}")
    check("parent gets day summary once done", "day_summary" in kinds(c, guardian))
    check("no nudge for a child who finished", "nudge" not in kinds(c, guardian))
    check("parent can ask a question",
          c.post(f"/parent/{guardian}/ask", {"text": "kitna time lagega?"})["answer"])
    note = c.get(f"/parent/{guardian}/thread")["messages"][0]
    check("voice note marked played", c.post(f"/notification/{note['id']}/played")["played_at"])

    check("report not ready the same night", c.get("/teacher/sharma/report/7B").get("set_on") != "Mon 30 Nov")
    c.post("/demo/clock", {"clock": "next"})
    report = c.get("/teacher/sharma/report/7B")
    check("next-morning report is for today",
          report["ready"] and report["set_on"] == "Mon 30 Nov" and report["total"] == 30,
          f"{report.get('finished')}/{report.get('total')}, avg {report.get('average')}%")
    check("report has bars and a suggestion", report["bars"] and report["suggestion"])
    check("teacher WhatsApp has the report note",
          any(m["kind"] == "teacher_report" for m in c.get("/teacher/sharma/whatsapp")["messages"]))
    check("class page loads", c.get("/teacher/sharma/class/7B")["recent"])


def maths_log_only():
    c = Client()
    sample = c.get("/teacher/verma/log/7B")["sample"]
    parsed = c.post("/log/parse", {"teacher_id": "verma", "section": "7B", "transcript": sample})
    check("maths log understood", parsed["understood"])
    check("maths log confirms", c.post(f"/log/{parsed['log_id']}/confirm")["status"] == "confirmed")
    check("maths homework refused", c.raw(f"/api/log/{parsed['log_id']}/suggestions")[0] == 409)


def sandboxes():
    a, b = Client(), Client()
    a.get("/meta"), b.get("/meta")
    a.post("/demo/clock", {"clock": "21:00"})
    check("one browser does not affect another", b.get("/sync")["clock"].endswith("14:00"))
    a.post("/demo/reset")
    check("reset restores the sandbox", a.get("/sync")["clock"].endswith("14:00"))


def guided(scenario):
    c = Client()
    c.get("/meta")
    c.post("/demo/scenario", {"scenario": scenario})
    last = len(c.get("/demo/state")["labels"]) - 1
    stuck = []
    for scene in range(last + 1):
        c.post("/demo/scene", {"scene": scene})
        before = c.get("/demo/state")
        if not before["done"]:
            c.post("/demo/play")
        after = c.get("/demo/state")
        if not after["done"]:
            stuck.append(scene)
    check(f"{scenario}: all {last + 1} scenes complete", not stuck, f"stuck at {stuck}" if stuck else "")
    who = "aman" if scenario == "struggling" else "riya"
    today = c.get(f"/student/{who}/today")["science"]
    check(f"{scenario}: {who} finished", today["state"] == "done", today["state"])
    report = c.get("/teacher/sharma/report/7B")
    check(f"{scenario}: report ready", report["ready"] and report["set_on"] == "Mon 30 Nov",
          f"{report.get('finished')}/{report.get('total')}")
    pct = (c.get(f"/student/{who}/session")["call"] or {}).get("pct")
    if scenario == "normal":
        check("normal: Riya 64% and 26/30 finished (README)", pct == 64 and report["finished"] == 26,
              f"{pct}%, {report['finished']}/30")
    if scenario == "struggling":
        check("struggling: Aman 3%", pct == 3, f"{pct}%")
    if scenario == "no_homework":
        check("no_homework: no call, run only", pct is None)
    if scenario == "skipped":
        card = c.get("/teacher/sharma/log/7B")["card"]
        check("skipped: gap flagged", card["continuity"] == "gap", card["continuity_line"])
    if scenario == "no_response":
        guardian = c.get(f"/student/{who}/session")["result"]["guardian"]["id"]
        check("no_response: 8 PM nudge sent", "nudge" in kinds(c, guardian))


section("App serves", app_serves)
section("Manual flow: teacher > parent > child > report", manual_flow)
section("Maths (log only)", maths_log_only)
section("Sandboxes", sandboxes)
for name in SCENARIOS:
    section(f"Guided demo: {name}", lambda: guided(name))

failed = [n for ok, n in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed else 0)
