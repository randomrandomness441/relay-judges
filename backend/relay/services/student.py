"""The child's evening: Leg 1 call, Leg 2 homework, Leg 3 Relay Run."""
from sqlmodel import Session, select

from .. import models as M
from ..engines import call as call_engine
from ..engines import chooser
from ..engines import homework as hw_engine
from ..engines import run as run_engine
from ..engines import slides
from ..engines.curriculum import Curriculum
from ..errors import conflict
from ..providers import llm
from ..world import TODAY
from . import common, notify, simulate

CALL_MINUTES = 5


def profile(s: Session, student_id: str) -> M.Student:
    return common.get(s, M.Student, student_id, "Student")


def context(s: Session, cur: Curriculum, student: M.Student) -> dict:
    """What tonight's science work is, based on the teacher's log."""
    assignment = f"sharma-{student.section_id}"
    log = common.log_on(s, assignment)
    hw, items = common.homework_for(s, log.id) if log else (None, [])
    if not log or log.status == "draft" or not hw or hw.status == "draft":
        return {"mode": "waiting", "log": log, "hw": None, "items": [], "new": [], "carried": []}
    new, carried = simulate.today_concepts(s, cur, student.section_id)
    full = hw.status == "assigned" and items and new
    return {"mode": "full" if full else "run_only", "log": log, "hw": hw, "items": items if full else [],
            "new": new, "carried": carried}


def _row(s, student_id) -> M.StudentDay | None:
    """Tonight's real session. Rows filled in for unplayed classmates don't count."""
    row = common.student_day(s, student_id)
    return None if row and row.simulated else row


def today(s: Session, cur: Curriculum, student_id: str) -> dict:
    student = profile(s, student_id)
    ctx, row = context(s, cur, student), _row(s, student_id)
    done_dates = common.done_dates(s, student_id)
    if row is None:
        done_dates.discard(TODAY)
    week, day = [], TODAY
    for _ in range(6):
        week.append({"day": day.strftime("%a").upper(), "done": day in done_dates, "today": day == TODAY})
        day = common.previous_school_day(day)
    minutes = (ctx["hw"].est_minutes if ctx["hw"] else 0)
    state = row.state if row else "not_started"
    return {
        "student": student.model_dump(), "first_name": student.name.split()[0],
        "streak": common.streak(done_dates, TODAY), "week": week[::-1],
        "science": {"mode": ctx["mode"], "state": state, "minutes": minutes, "questions": len(ctx["items"]),
                    "paused": bool(row and row.paused_at),
                    "batons": row.height if row and row.state == "done" else None},
    }


def _due_levels(s, cur, student_id: str, include_all: bool) -> dict[str, int]:
    rows = s.exec(select(M.ConceptMastery).where(M.ConceptMastery.student_id == student_id)
                  .order_by(M.ConceptMastery.due_on, M.ConceptMastery.level))
    return {r.concept_id: r.level for r in rows
            if r.concept_id in cur.bank and (include_all or r.due_on <= TODAY.isoformat())}


def _start_run(s, cur, student, row, ctx) -> dict:
    # The guided demo keeps the fixed ladder so its numbers repeat; children get the scored chooser.
    engine = run_engine if llm.scripted() else chooser
    new_first = ctx["new"] + ctx["carried"]
    if row.concept_levels:
        levels = {c: row.concept_levels[c] for c in new_first if c in row.concept_levels}
        return engine.start(cur, levels, _due_levels(s, cur, student.id, False))
    # No call tonight: start from what the child showed before.
    known = _due_levels(s, cur, student.id, True)
    levels = {c: known.get(c, 1) for c in ctx["new"] if c in cur.bank}
    due = _due_levels(s, cur, student.id, False)
    return engine.start(cur, levels, due if levels or due else known)


def start_session(s: Session, cur: Curriculum, student_id: str) -> dict:
    student = profile(s, student_id)
    ctx = context(s, cur, student)
    if ctx["mode"] == "waiting":
        raise conflict("Ma'am has not sent today's homework yet.")
    row = common.student_day(s, student_id)
    if row and row.simulated:
        for old in s.exec(select(M.Notification).where(M.Notification.key == f"sum:{TODAY}:{student_id}")):
            s.delete(old)
        s.delete(row)
        s.flush()
        row = None
    if row is None:
        row = M.StudentDay(student_id=student_id, date=TODAY.isoformat())
    if row.state == "not_started":
        if ctx["mode"] == "full":
            row.state = "leg1"
            row.progress = {"call": call_engine.start(cur, ctx["new"], ctx["carried"], student.name.split()[0])}
        else:
            run = _start_run(s, cur, student, row, ctx)
            row.state = "leg3"
            row.progress = {"run": run}
    row.paused_at = None
    s.add(row)
    s.flush()
    if row.state == "leg3" and row.progress["run"]["done"]:
        _finish(s, cur, student, row)
    return {"day_id": row.id, "state": row.state}


def _day(s: Session, day_id: int) -> tuple[M.StudentDay, M.Student]:
    row = common.get(s, M.StudentDay, day_id, "Session")
    if row.date != TODAY.isoformat() or row.simulated:
        raise conflict("This session is closed.")
    return row, profile(s, row.student_id)


def _expect(row, state):
    if row.state != state:
        raise conflict(f"This step is not open (session is at {row.state}).")


def call_turn(s: Session, cur: Curriculum, day_id: int, said: str) -> dict:
    row, student = _day(s, day_id)
    _expect(row, "leg1")
    before = row.progress["call"]
    if before["done"]:
        raise conflict("The call is already finished.")
    state = call_engine.answer(cur, before, said, judge=llm.call_judge(cur))
    turn = state["turns"][-1]
    s.add(M.CallTurn(student_day_id=row.id, **{k: turn[k] for k in
                                               ("phase", "concept_id", "prompt", "answer", "help_level", "credit")}))
    row.progress = {**row.progress, "call": state}
    row.paused_at = None
    if state["done"]:
        row.understanding_pct = state["pct"]
        row.concept_levels = {c["id"]: c["level"] for c in state["concepts"]}
        row.misconceptions = state["misconceptions"]
    s.add(row)
    return view(s, cur, student.id)


def advance(s: Session, cur: Curriculum, day_id: int) -> dict:
    """The child taps the button that opens the next step."""
    row, student = _day(s, day_id)
    ctx = context(s, cur, student)
    progress = dict(row.progress)
    row.paused_at = None
    if row.state == "leg1" and progress["call"]["done"]:
        items = [common.rubric(cur, i, ctx["new"]) for i in ctx["items"]]
        progress["hw"] = hw_engine.start(items, row.concept_levels)
        row.state = "leg2"
    elif row.state == "leg2" and not progress["hw"]["done"]:
        current = progress["hw"]["items"][progress["hw"]["index"]]
        if current["status"] != "done":
            raise conflict("Answer this question first.")
        progress["hw"] = hw_engine.advance(progress["hw"])
    else:
        raise conflict("There is nothing to move on to yet.")
    if row.state == "leg2" and progress["hw"]["done"]:
        progress["run"] = _start_run(s, cur, student, row, ctx)
        row.state = "leg3"
    row.progress = progress
    s.add(row)
    s.flush()
    if row.state == "leg3" and progress["run"]["done"]:
        _finish(s, cur, student, row)
    return view(s, cur, student.id)


def homework_answer(s: Session, cur: Curriculum, day_id: int, said: str) -> dict:
    row, student = _day(s, day_id)
    _expect(row, "leg2")
    state = row.progress["hw"]
    item = state["items"][state["index"]]
    if item["status"] == "done":
        raise conflict("This question is finished. Tap Next.")
    ctx = context(s, cur, student)
    verdict = llm.judge_homework(cur, item, said)
    state = hw_engine.answer(cur, state, said, row.concept_levels, ctx["log"].teacher_examples, verdict)
    item = state["items"][state["index"]]
    if item["story"]:
        item["story"] = llm.story(cur, item, item["story"], said)
        item["last_story_concept"] = item["story"]["concept_id"]
    last = state["last"]
    s.add(M.Attempt(student_day_id=row.id, leg="homework", item_ref=last["ref"], answer=said, idea_ok=last["idea_ok"],
                    english_ok=last["english_ok"], tries=last["tries"], story_shown=last["story_shown"]))
    row.progress = {**row.progress, "hw": state}
    row.paused_at = None
    s.add(row)
    return view(s, cur, student.id)


def run_answer(s: Session, cur: Curriculum, day_id: int, said: str) -> dict:
    row, student = _day(s, day_id)
    _expect(row, "leg3")
    before = row.progress["run"]
    question = run_engine.current(cur, before)
    if question is None:
        raise conflict("The run is finished.")
    item = cur.bank[question["concept_id"]]["run"][f"r{question['rung']}"]
    engine = chooser if before.get("chooser") == "scored" else run_engine
    state = engine.answer(cur, before, said, llm.judge_run(item, said))
    last = state["last"]
    tries = before["results"][question["concept_id"]]["misses"] + 1
    s.add(M.Attempt(student_day_id=row.id, leg="run", item_ref=question["concept_id"], rung=question["rung"], answer=said,
                    idea_ok=last["correct"], english_ok=last["english_ok"], tries=tries, story_shown=bool(last["story"])))
    row.progress = {**row.progress, "run": state}
    row.paused_at = None
    s.add(row)
    s.flush()
    if state["done"]:
        _finish(s, cur, student, row)
    return view(s, cur, student.id)


def _finish(s, cur, student, row: M.StudentDay) -> None:
    run = row.progress["run"]
    row.state = "done"
    row.finished_at = common.now(s)
    row.height = run_engine.summary(cur, run)["batons"]
    if row.understanding_pct is None:
        row.concept_levels = {c: r["height"] for c, r in run["results"].items() if r["tries"]}
    s.add(row)
    for concept_id in set(row.concept_levels) | set(run["results"]):
        result = run["results"].get(concept_id)
        tried = bool(result and result["tries"])
        level = result["height"] if tried else row.concept_levels.get(concept_id, 0)
        weak = bool(result and result["weak"])
        mastery = s.get(M.ConceptMastery, (student.id, concept_id)) or \
            M.ConceptMastery(student_id=student.id, concept_id=concept_id)
        mastery.level, mastery.last_seen = level, TODAY.isoformat()
        mastery.due_on = run_engine.next_due(TODAY, level, weak).isoformat()
        s.add(mastery)
    s.flush()
    notify.day_summary(s, cur, student, common.now(s))


def pause(s: Session, day_id: int) -> dict:
    row, _ = _day(s, day_id)
    row.paused_at = common.now(s)
    s.add(row)
    return {"paused": True}


def _percentile(s, student: M.Student, height: int) -> int:
    others = [x for x in common.roster(s, student.section_id) if x.id != student.id]
    below = sum(simulate.peer_height(x) < height for x in others)
    return round(100 * below / len(others))


def view(s: Session, cur: Curriculum, student_id: str) -> dict:
    """Everything the leg screens need, including the sample answer for the current prompt."""
    student = profile(s, student_id)
    ctx, row = context(s, cur, student), _row(s, student_id)
    out = {"first_name": student.name.split()[0], "section": student.section_id, "mode": ctx["mode"],
           "state": row.state if row else "not_started", "day_id": row.id if row else None,
           "paused": bool(row and row.paused_at), "call": None, "homework": None, "run": None, "result": None,
           "slide": None}
    if row is None:
        return out
    if call := row.progress.get("call"):
        marks = lambda level: "yes" if level >= 3 else "half" if level >= 1 else "no"
        out["call"] = {
            "turns": call["turns"], "prompt": call["prompt"], "done": call["done"], "pct": call["pct"],
            "concepts": [{"id": c["id"], "label": cur.label(c["id"]), "mark": marks(c["level"]), "level": c["level"]}
                         for c in call["concepts"]],
            "sample": "" if call["done"] else call_engine.sample_answer(cur, student.persona, call["prompt"]),
        }
    if hw := row.progress.get("hw"):
        if not hw["done"]:
            item = hw["items"][hw["index"]]
            public = {k: item[k] for k in ("ref", "source", "number", "page", "prompt_en", "useful_words", "tries",
                                           "said", "verdict", "status", "story", "model_en", "idea_ok", "english_ok")}
            out["homework"] = {"index": hw["index"], "total": len(hw["items"]), "item": public,
                               "bars": [i["verdict"] if i["status"] == "done" else "now" if n == hw["index"] else None
                                        for n, i in enumerate(hw["items"])],
                               "sample": hw_engine.sample_answer(item, student.persona)}
    if run := row.progress.get("run"):
        question = run_engine.current(cur, run)
        last = run["last"]
        out["run"] = {"question": question, "asked": run["asked"], "max": run_engine.MAX_QUESTIONS,
                      "batons": sum(r["height"] for r in run["results"].values()),
                      "label": cur.label(question["concept_id"]) if question else None, "last": last,
                      "pick": run.get("pick"),
                      "sample": run_engine.sample_answer(cur, run, student.persona)}
        if row.state == "done":
            summary = run_engine.summary(cur, run)
            out["result"] = {**summary, "streak": common.student_streak(s, student.id),
                             "percentile": _percentile(s, student, summary["batons"]),
                             "guardian": notify.guardian_of(s, student.id).model_dump()}
    out["slide"] = _slide(cur, row, out)
    return out


def _slide(cur: Curriculum, row: M.StudentDay, out: dict) -> dict | None:
    if row.state == "leg1" and out["call"]:
        call = row.progress["call"]
        return slides.call_slide(cur, {**call, "concepts": out["call"]["concepts"]})
    if row.state == "leg2" and out["homework"]:
        return slides.homework_slide(cur, row.progress["hw"])
    if row.state == "leg3" and out["run"] and out["run"]["question"]:
        return slides.run_slide(cur, row.progress["run"], out["run"]["question"], run_engine.MAX_QUESTIONS)
    return None
