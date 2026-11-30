"""SQLModel tables. Curriculum tables are read-only; each browser sandbox is its own SQLite file."""
from typing import Optional

from sqlalchemy import JSON
from sqlmodel import Field, SQLModel


def J(factory=list):
    return Field(default_factory=factory, sa_type=JSON)


# ---- curriculum ----
class CurriculumRow(SQLModel):
    id: str = Field(primary_key=True)
    parent: str = Field(index=True)
    order: int = 0
    data: dict = J(dict)


class Chapter(CurriculumRow, table=True):
    pass


class Section(CurriculumRow, table=True):
    pass


class Concept(CurriculumRow, table=True):
    pass


class Activity(CurriculumRow, table=True):
    pass


class Question(CurriculumRow, table=True):
    pass


class BankItem(CurriculumRow, table=True):
    pass


CURRICULUM_TABLES = {"chapter": Chapter, "section": Section, "concept": Concept, "activity": Activity,
                     "question": Question, "bank": BankItem}


# ---- school ----
class School(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    exam_language: str = "en"
    home_language: str = "hi"


class ClassSection(SQLModel, table=True):
    id: str = Field(primary_key=True)  # "7B"
    school_id: str
    grade: int = 7


class Teacher(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    honorific: str
    subject_id: str


class Subject(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    chapter_id: str


class Assignment(SQLModel, table=True):
    id: str = Field(primary_key=True)
    teacher_id: str = Field(index=True)
    section_id: str = Field(index=True)
    subject_id: str


class Period(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    section_id: str
    day: str
    number: int
    start: str
    assignment_id: str = Field(index=True)


class Student(SQLModel, table=True):
    id: str = Field(primary_key=True)
    name: str
    section_id: str = Field(index=True)
    roll: int
    gender: str
    persona: str = "riya"  # which sample-answer script "Use sample answer" follows
    ability: float = 0.6


class Guardian(SQLModel, table=True):
    id: str = Field(primary_key=True)
    student_id: str = Field(index=True)
    name: str
    relation: str
    phone: str
    reads_text: bool = False


# ---- daily loop ----
class TeachingLog(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    assignment_id: str = Field(index=True)
    date: str = Field(index=True)
    status: str = "draft"  # draft | confirmed | no_class
    sections_covered: list = J()
    activities_done: list = J()
    teacher_examples: list = J()
    pages: Optional[str] = None
    continuity: str = "continues"
    gap_sections: list = J()
    raw_transcript: str = ""
    confirmed_at: Optional[str] = None
    next_step_choice: Optional[str] = None


class Homework(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    teaching_log_id: int = Field(index=True)
    status: str = "draft"  # draft | none | assigned
    approved_at: Optional[str] = None
    est_minutes: int = 0


class HomeworkItem(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    homework_id: int = Field(index=True)
    source: str  # book | teacher
    question_id: Optional[str] = None
    custom_text: Optional[str] = None
    keywords: list = J()
    order: int = 0


class StudentDay(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    student_id: str = Field(index=True)
    date: str = Field(index=True)
    subject: str = "science"
    state: str = "not_started"  # not_started | leg1 | leg2 | leg3 | done
    paused_at: Optional[str] = None
    understanding_pct: Optional[int] = None
    concept_levels: dict = J(dict)
    misconceptions: list = J()
    progress: dict = J(dict)  # engine state for the three legs
    height: int = 0
    simulated: bool = False
    finished_at: Optional[str] = None


class LessonRun(SQLModel, table=True):
    """One child's goal lesson on one day."""
    id: Optional[int] = Field(default=None, primary_key=True)
    student_id: str = Field(index=True)
    date: str = Field(index=True)
    subject: str  # math | sci
    state: dict = J(dict)


class CallTurn(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    student_day_id: int = Field(index=True)
    phase: str
    concept_id: Optional[str] = None
    prompt: str
    answer: str
    help_level: str = "none"
    credit: float = 0.0


class Attempt(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    student_day_id: int = Field(index=True)
    leg: str  # homework | run
    item_ref: str
    rung: Optional[int] = None
    answer: str
    idea_ok: bool = False
    english_ok: bool = False
    tries: int = 1
    story_shown: bool = False


class ConceptMastery(SQLModel, table=True):
    student_id: str = Field(primary_key=True)
    concept_id: str = Field(primary_key=True)
    level: int = 0
    last_seen: str = ""
    due_on: str = ""


class Notification(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    key: str = Field(unique=True, index=True)  # makes creation idempotent
    to: str  # guardian | teacher
    recipient_id: str = Field(index=True)
    kind: str  # hw_heads_up | nudge | day_summary | teacher_nudge | teacher_report
    text: str
    audio_text: str = ""
    link: Optional[str] = None
    created_at: str  # demo-clock time at which it becomes visible
    played_at: Optional[str] = None


class SandboxMeta(SQLModel, table=True):
    id: int = Field(default=1, primary_key=True)
    version: int = 1
    clock: str = "2026-11-30T14:00"
    scenario: str = "normal"
    scene: int = 0


class AnswerLog(SQLModel, table=True):
    """One thing a child did in a lesson: a question answered, a doubt asked, or a worry to look at."""
    id: Optional[int] = Field(default=None, primary_key=True)
    student_id: str = Field(index=True)
    date: str = Field(index=True)
    subject: str  # math | sci
    kind: str  # question | doubt | safety
    question: str = ""
    idea: str = ""
    said: str = ""
    outcome: Optional[str] = None  # correct | helped | not_yet
    tries: int = 0


class ChildSummary(SQLModel, table=True):
    """A child's day in one subject, worked out from the answers after each one."""
    id: Optional[int] = Field(default=None, primary_key=True)
    student_id: str = Field(index=True)
    date: str = Field(index=True)
    subject: str
    answered: int = 0
    total: int = 0
    score: Optional[int] = None  # out of 100, over the questions answered
    status: str = "in_progress"  # in_progress | completed | ended_early
    hard: list = J()  # ideas that needed help
    doubts: int = 0
    flag: bool = False  # the teacher should speak with this child


class Message(SQLModel, table=True):
    """Something one person wants another to hear: teacher to parent, parent or child to teacher. Stays in the app."""
    id: Optional[int] = Field(default=None, primary_key=True)
    date: str = Field(index=True)
    student_id: str = Field(index=True)  # the child it is about
    sender: str  # teacher | parent | child
    to: str = Field(index=True)  # teacher | parent
    kind: str = "note"  # note | homework | question | absence | meeting | worry
    text: str = ""
    heard: bool = False
