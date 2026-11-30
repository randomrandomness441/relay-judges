"""AI mode. Claude improves teacher-log parsing, answer judging and stories.

Every function falls back to the keyless engines: with no key, on any API error, or if the model
returns something that doesn't check out against the curriculum. Callers never see a failure.
"""
import json
import logging
from contextlib import contextmanager
from contextvars import ContextVar
from functools import lru_cache
from typing import Literal

import anthropic
from pydantic import BaseModel

from .. import config
from ..engines import call as call_engine
from ..engines import teacher_log
from ..world import TODAY

log = logging.getLogger("relay.llm")

DEFAULT_MODEL = "claude-opus-5-5"
# Models that accept `output_config.effort` and server-side refusal fallbacks.
MODERN_MODELS = ("claude-opus-5", "claude-sonnet-5-5", "claude-fable-5")
TIMEOUT_SECONDS = 20.0

_scripted: ContextVar[bool] = ContextVar("relay_scripted", default=False)


@contextmanager
def keyless():
    """The guided demo stays fast and repeatable even when a key is set."""
    token = _scripted.set(True)
    try:
        yield
    finally:
        _scripted.reset(token)


def scripted() -> bool:
    return _scripted.get()


def ai_mode() -> bool:
    return bool(config.env("ANTHROPIC_API_KEY"))


@lru_cache(maxsize=4)
def _client(api_key: str) -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=api_key, timeout=TIMEOUT_SECONDS, max_retries=1)


def _ask(system: str, user: str, schema: type[BaseModel]):
    """One structured request. Returns the parsed object, or None to use the keyless path."""
    if _scripted.get() or not ai_mode():
        return None
    model = config.env("RELAY_CLAUDE_MODEL") or DEFAULT_MODEL
    extra = {}
    if model.startswith(MODERN_MODELS):
        extra = {"output_config": {"effort": "low"}, "betas": ["server-side-fallback-2026-07-01"],
                 "fallbacks": "default"}
    try:
        response = _client(config.env("ANTHROPIC_API_KEY")).beta.messages.parse(
            model=model, max_tokens=8000, system=system, output_format=schema,
            messages=[{"role": "user", "content": user}], **extra)
        if response.stop_reason in ("refusal", "max_tokens"):
            log.warning("Claude stopped with %s; using the keyless path", response.stop_reason)
            return None
        return response.parsed_output
    except (anthropic.APIError, ValueError) as error:
        log.warning("Claude request failed (%s); using the keyless path", type(error).__name__)
        return None


# ---- teacher log ----
class LessonCard(BaseModel):
    section: str
    pages: str | None
    sections_covered: list[str]
    activities_done: list[str]
    teacher_examples: list[str]
    confidence: float


class TeacherReply(BaseModel):
    intent: Literal["lesson_report", "correction", "confirm", "no_class", "question_or_other"]
    cards: list[LessonCard]
    clarifying_question: str | None


@lru_cache(maxsize=1)
def _teacher_prompt() -> str:
    document = (config.DOCS_DIR / "teacher_agent_prompt.md").read_text(encoding="utf-8")
    return document.split("```")[1].strip()


def _catalog(cur, subject: str) -> str:
    sections = [{"id": i, "number": cur.number(i), "title": cur.sections[i]["title"],
                 "pages": cur.sections[i].get("pages"), "concept_ids": cur.sections[i].get("concept_ids", []),
                 "activity_ids": cur.sections[i].get("activity_ids", [])} for i in cur.leaf_sections(subject)]
    activities = [{"id": i, "title": a["title"], "page": a["page"], "what_happens": a["what_happens"]}
                  for i, a in cur.activities.items() if cur.subject_of(i) == subject]
    chapter = cur.chapters[subject]
    return json.dumps({"chapter_id": chapter["id"], "title": chapter["title"], "sections": sections,
                       "activities": activities}, ensure_ascii=False)


def parse_log(cur, transcript, subject, section, teacher):
    fallback = lambda: teacher_log.parse(cur, transcript, subject, section)
    if _scripted.get() or not ai_mode():
        return fallback()
    system = _teacher_prompt()
    for key, value in {"teacher_name": teacher.name, "teacher_honorific": teacher.honorific, "subject": subject,
                       "sections": json.dumps([section]), "now": f"{TODAY} afternoon",
                       "timetable": section, "section": section, "catalog": _catalog(cur, subject),
                       "state": "awaiting_lesson", "draft_cards": "none", "parent_notify_time": "4 PM"}.items():
        system = system.replace("{{" + key + "}}", value)
    system += ("\n\nBuild note: this message is a teaching log for section " + section + ". For each card give "
               "sections_covered and activities_done using only ids from the catalog. Ignore homework.")
    reply = _ask(system, transcript, TeacherReply)
    if reply is None:
        return fallback()
    base = {"section": section, "pages": None, "sections_covered": [], "activities_done": [],
            "teacher_examples": [], "confidence": 0.0}
    if reply.intent == "no_class":
        return {**base, "intent": "no_class"}
    card = next((c for c in reply.cards if c.section == section), reply.cards[0] if reply.cards else None)
    leaf = cur.leaf_sections(subject)
    covered = sorted({s for s in card.sections_covered if s in leaf}, key=leaf.index) if card else []
    if not covered or card.confidence < 0.6:
        return fallback()
    return {**base, "intent": "lesson_report", "pages": card.pages, "sections_covered": covered,
            "activities_done": [a for a in card.activities_done
                                if a in cur.activities and cur.subject_of(a) == subject],
            "teacher_examples": card.teacher_examples[:3], "confidence": card.confidence}


# ---- judging ----
class ConceptEvidence(BaseModel):
    concept_id: str
    evidence: Literal["explains", "recalls", "none"]


class CallJudgement(BaseModel):
    concepts: list[ConceptEvidence]


def call_judge(cur):
    """Evidence per concept for the Understanding Call. One request per distinct answer."""
    if _scripted.get() or not ai_mode():
        return None
    cache: dict[str, dict | None] = {}

    def judge(concept_id: str, said: str):
        if said not in cache:
            rubric = [{"concept_id": c, "idea": cur.concepts[c]["statement"]} for c in cur.bank]
            system = ("You judge what a Class 7 child's spoken answer (Hindi, English or Hinglish, from speech "
                      "recognition) shows about each science idea. 'explains' means the whole idea in their own "
                      "words; 'recalls' means a correct part of it; 'none' means absent, wrong, or they said they "
                      "don't know. Judge only what was said.\nIdeas: " + json.dumps(rubric, ensure_ascii=False))
            result = _ask(system, said, CallJudgement)
            cache[said] = None if result is None else {c.concept_id: c.evidence for c in result.concepts}
        found = cache[said]
        if found is None or concept_id not in found:
            return call_engine.evidence(cur, concept_id, said)
        return None if found[concept_id] == "none" else found[concept_id]

    return judge


class HomeworkJudgement(BaseModel):
    ideas_present: list[int]
    answered_in_english: bool


def judge_homework(cur, item, said):
    ideas = [{"index": i, "idea_words": group} for i, group in enumerate(item["idea_groups"])]
    system = ("A Class 7 child answers a science homework question by voice. Report which of the numbered ideas "
              "the answer correctly expresses, in any language (a negated or wrong statement does not count), and "
              "whether the answer is mostly in English using at least one relevant English science word. Be generous "
              "with speech-recognition and grammar slips.\n"
              + json.dumps({"question": item["prompt_en"], "model_answer": item["model_en"], "ideas": ideas},
                           ensure_ascii=False))
    result = _ask(system, said, HomeworkJudgement)
    if result is None:
        return None
    valid = [i for i in result.ideas_present if 0 <= i < len(item["idea_groups"])]
    return {"hit": valid, "english_ok": result.answered_in_english}


class RunJudgement(BaseModel):
    correct: bool


def judge_run(item, said):
    """Multiple choice stays keyless; open answers may be judged by Claude."""
    if item["type"] == "mcq":
        return None
    system = ("Is this Class 7 child's spoken answer scientifically correct and complete enough for the question? "
              "Ignore grammar. 'I don't know' is not correct.\n"
              + json.dumps({"question": item["q"], "expected_ideas": item["keywords"]}, ensure_ascii=False))
    result = _ask(system, said, RunJudgement)
    return None if result is None else result.correct


class StoryVariant(BaseModel):
    story: str


def story(cur, item, original, said):
    """Retell the bank story so it answers what this child actually said."""
    if not original["concept_id"]:
        return original
    system = ("Rewrite this short teaching story in simple Roman-script Hinglish for a 12 year old, at most 55 words, "
              "keeping the same analogy and facts. Gently address the gap in the child's answer. Do not give the "
              "English answer to the question.\n"
              + json.dumps({"question": item["prompt_en"], "story": original["text"],
                            "teacher_example": original["example"],
                            "fact": cur.concepts[original["concept_id"]]["statement"]}, ensure_ascii=False))
    result = _ask(system, said, StoryVariant)
    return {**original, "text": result.story} if result and result.story.strip() else original
