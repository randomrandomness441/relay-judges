"""Turns the lesson state into one voice-first slide.

A slide is a list of frames (picture + spoken line), then what to do next: listen for an answer or
move on by itself. The picture comes from seed/sci7_ch10_slides.json; the words come from the same
engines and bank the lesson already uses. Pure functions: state in, slide out.
"""
import json
import re
from functools import lru_cache

from .. import config
from .curriculum import Curriculum

SLIDES_FILE = "sci7_ch10_slides.json"
OPTIONS = re.compile(r"\s+A\)\s.*$")
PRAISE = {"Wah, sahi!", "Bilkul theek pakda!", "Kya baat hai! Bahut achha socha."}


@lru_cache(maxsize=1)
def visuals() -> dict:
    return json.loads((config.SEED_DIR / SLIDES_FILE).read_text(encoding="utf-8"))


def scene(concept_id: str | None, stage: str = "ask") -> dict:
    """The picture for a concept at one stage ('ask', 'hint' or 'reveal'), or the plain plant."""
    pictures = visuals()
    return pictures["concepts"].get(concept_id, {}).get(stage) or pictures["default"]


def frame(purpose: str, concept_id: str | None, stage: str, text: str, lang: str = "hi-IN",
          caption: str | None = None) -> dict:
    return {"purpose": purpose, "scene": scene(concept_id, stage), "text": text, "lang": lang,
            "caption": caption if caption is not None else text}


def _slide(id_: str, concept_id, frames, lang: str | None, choices=None, hint=None, words=None,
           advance: bool = False, progress=None) -> dict:
    return {"id": id_, "concept_id": concept_id, "purpose": frames[0]["purpose"], "frames": frames,
            "listen": {"lang": lang} if lang else None, "choices": choices, "hint": hint, "words": words or [],
            "advance": advance, "progress": progress}


def _hint(cur, concept_id) -> dict | None:
    entry = cur.bank.get(concept_id)
    return frame("hint", concept_id, "hint", entry["call"]["hint_hi"]) if entry else None


def call_slide(cur: Curriculum, call: dict) -> dict:
    prompt, turns = call["prompt"], call["turns"]
    cid = prompt["concept_id"]
    frames = []
    if turns and turns[-1]["ack"]:
        last = turns[-1]
        good = last["credit"] > 0 or last["ack"] in PRAISE
        frames.append(frame("correct" if good else "fix", last["concept_id"], "reveal" if good else "hint",
                            last["ack"]))
    purpose = "reward" if call["done"] else "hint" if prompt["step"] == "hint" else "ask"
    # The misconception trap and the choice step keep the picture neutral so it gives nothing away.
    stage = "hint" if prompt["step"] == "hint" else "ask"
    frames.append(frame(purpose, cid, stage, prompt["text"]))
    concepts = call["concepts"]
    return _slide(f"call:{len(turns)}", cid, frames, None if call["done"] else "hi-IN",
                  choices=prompt["choices"], hint=None if call["done"] else _hint(cur, cid),
                  advance=call["done"],
                  progress={"done": sum(c["level"] > 0 for c in concepts), "total": len(concepts)})


def homework_slide(cur: Curriculum, hw: dict) -> dict:
    item = hw["items"][hw["index"]]
    known = [c for c in item["concept_ids"] if c in cur.bank]
    story = item["story"]
    cid = (story or {}).get("concept_id") or (known[0] if known else None)
    done = item["status"] == "done"
    question_lang = "en-IN" if item["source"] == "book" else "hi-IN"
    ask = frame("ask", cid, "ask", item["prompt_en"], question_lang)
    if done:
        if item["verdict"] == "passed":
            frames = [frame("correct", cid, "reveal", "Ekdum sahi! Baton pass ho gaya.")]
        else:
            frames = [frame("fix", cid, "reveal", "Achhi koshish! Aise bol sakte ho."),
                      frame("fix", cid, "reveal", item["model_en"], "en-IN")]
    elif item["verdict"] == "say_english":
        frames = [frame("say_english", cid, "reveal", "Sahi idea! Ab English mein bolo."),
                  frame("say_english", cid, "reveal", item["model_en"], "en-IN")]
    elif story:
        lead = "Aadha sahi! Ek cheez aur hai, suno." if item["verdict"] == "story_partial" else "Koi baat nahi. Kahani suno."
        text = story["text"] + (f" Ma'am ne kaha tha: {story['example']}." if story["example"] else "")
        frames = [frame("fix", cid, "reveal", lead), frame("fix", cid, "reveal", text), {**ask, "purpose": "fix"}]
    else:
        frames = [ask]
    return _slide(f"hw:{hw['index']}:{item['tries']}:{item['status']}", cid, frames, None if done else "en-IN",
                  hint=None if done else _hint(cur, cid), words=[] if done else item["useful_words"],
                  advance=done, progress={"done": hw["index"] + done, "total": len(hw["items"])})


def spoken_question(question: dict) -> tuple[str, str]:
    """(what is read aloud, what is written) for a run question."""
    written = OPTIONS.sub("", question["q"])
    if not question["options"]:
        return written, written
    spoken = " ".join(f"{letter}. {option[0].upper() + option[1:]}." for letter, option in zip("ABC", question["options"]))
    return f"{written} {spoken}", written


def run_slide(cur: Curriculum, run: dict, question: dict, most: int) -> dict:
    cid, last = question["concept_id"], run["last"]
    spoken, written = spoken_question(question)
    ask = frame("ask", cid, "ask", spoken, "en-IN", written)
    frames = []
    if last and last["say_english"]:
        frames = [frame("say_english", cid, "reveal", "Sahi idea! Ab English mein bolo."),
                  frame("say_english", cid, "reveal", last["say_english"], "en-IN")]
    elif last and last["correct"]:
        frames = [frame("correct", last["concept_id"], "reveal", "Sahi! Baton pass ho gaya."), ask]
    elif last:
        frames = [frame("fix", last["concept_id"], "reveal", "Abhi nahi. Kahani suno."),
                  frame("fix", last["concept_id"], "reveal", last["story"]), ask]
    else:
        frames = [ask]
    nudge = int(bool(last and last["say_english"]))
    return _slide(f"run:{run['asked']}:{nudge}:{cid}:{question['rung']}", cid, frames, "en-IN",
                  choices=question["options"], hint=_hint(cur, cid),
                  progress={"done": run["asked"], "total": most})
