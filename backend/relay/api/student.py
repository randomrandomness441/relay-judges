from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field

from .. import sandbox
from ..agent import run
from ..services import board, classroom, lesson, progress, report_app, student
from .deps import sid
from .teacher import read, write

router = APIRouter(prefix="/api")


class StartIn(BaseModel):
    student_id: str


class AnswerIn(BaseModel):
    answer: str = Field(min_length=1, max_length=1000)


@router.get("/student/{student_id}/today")
def today(student_id: str, me: str = Depends(sid)):
    return read(me, student.today, student_id)


@router.get("/student/{student_id}/session")
def session_view(student_id: str, me: str = Depends(sid)):
    return read(me, student.view, student_id)


@router.get("/app/{student_id}/report")
def app_report(student_id: str, me: str = Depends(sid)):
    return read(me, report_app.report, student_id)


class LessonIn(BaseModel):
    answer: str | None = Field(default=None, min_length=1, max_length=300)
    option: int | None = Field(default=None, ge=0, le=9)


@router.get("/lesson/{student_id}")
def lesson_view(student_id: str, subject: str = "sci", me: str = Depends(sid)):
    return read(me, lesson.view, student_id, subject)


@router.post("/lesson/{student_id}/start")
def lesson_start(student_id: str, subject: str = "sci", greet: bool = False, second: bool = False, me: str = Depends(sid)):
    return write(me, lesson.start, student_id, subject, greet, second)


@router.post("/lesson/{student_id}/answer")
def lesson_answer(student_id: str, body: LessonIn, subject: str = "sci", me: str = Depends(sid)):
    return write(me, lesson.answer, student_id, subject, body.answer, body.option)


@router.post("/lesson/{student_id}/recall")
def lesson_recall(student_id: str, subject: str = "sci", me: str = Depends(sid)):
    return write(me, lesson.recall, student_id, subject)


@router.get("/call-parent/{student_id}")
def parent_call(student_id: str, me: str = Depends(sid)):
    return read(me, lesson.parent_report, student_id)


class Turn(BaseModel):
    q: str = Field(max_length=500)
    a: str = Field(max_length=800)


class VoiceContext(BaseModel):
    subject: str | None = Field(default=None, pattern="^(sci|math)$")
    section: str | None = Field(default=None, pattern="^7[AB]$")
    view: str | None = Field(default=None, max_length=20)
    child: str | None = Field(default=None, max_length=20)
    ids: list[str] = Field(default=[], max_length=60)
    draft: str | None = Field(default=None, max_length=500)  # a message waiting for "भेज दो"
    pick: bool = False  # a child was tapped on screen


class AgentIn(BaseModel):
    said: str = Field(min_length=1, max_length=500)
    context: VoiceContext = VoiceContext()  # teacher: what is on screen
    last: str = Field(default="", max_length=900)  # what Relay just said
    history: list[Turn] = Field(default=[], max_length=20)  # parent
    subject: str = Field(default="sci", pattern="^(sci|math)$")  # child


@router.post("/agent/{role}/{who}")
def agent(role: str, who: str, body: AgentIn, me: str = Depends(sid)):
    """Every spoken sentence from every screen comes here."""
    return write(me, run.turn, role, who, body.model_dump())


@router.get("/relay-class/{section}")
def relay_class(section: str, subject: str = "sci", me: str = Depends(sid)):
    return read(me, lesson.class_summary, section, subject)


@router.get("/relay-student/{student_id}")
def relay_student(student_id: str, subject: str = "sci", me: str = Depends(sid)):
    return read(me, lesson.student_report, student_id, subject)


@router.get("/teacher-voice/{teacher_id}")
def teacher_hello(teacher_id: str, me: str = Depends(sid)):
    return read(me, lambda s, _cur: classroom.hello(s, teacher_id))


class NoteIn(BaseModel):
    text: str = Field(min_length=3, max_length=1000)
    id: int | None = None


class PracticeIn(BaseModel):
    concept: str = Field(max_length=30)


@router.get("/board/child/{student_id}")
def board_child(student_id: str, me: str = Depends(sid)):
    return write(me, board.child, student_id)


@router.post("/board/child/{student_id}/practice")
def board_practice(student_id: str, body: PracticeIn, me: str = Depends(sid)):
    return write(me, board.start_practice, student_id, body.concept)


@router.get("/board/class/{section}")
def board_class(section: str, me: str = Depends(sid)):
    return write(me, board.classroom_view, section)


@router.get("/board/notes/{teacher_id}/{section}")
def board_notes(teacher_id: str, section: str, me: str = Depends(sid)):
    return read(me, board.lesson_notes, teacher_id, section)


@router.post("/board/notes/{teacher_id}/{section}")
def board_save(teacher_id: str, section: str, body: NoteIn, me: str = Depends(sid)):
    return write(me, board.save_note, teacher_id, section, body.text, body.id)


@router.get("/relay-week/{section}")
def relay_week(section: str, subject: str = "sci", me: str = Depends(sid)):
    return read(me, lambda s, _cur: progress.class_week(s, section, subject))


@router.get("/relay-week-student/{student_id}")
def relay_week_student(student_id: str, subject: str = "sci", me: str = Depends(sid)):
    return read(me, lambda s, _cur: progress.child_week(s, student_id, subject))


@router.post("/relay-class/{section}/sample")
def relay_class_sample(section: str, subject: str = "sci", me: str = Depends(sid)):
    return write(me, lesson.sample_class, section, subject)


@router.post("/session/start")
def start(body: StartIn, me: str = Depends(sid)):
    return write(me, student.start_session, body.student_id)


@router.post("/session/{day_id}/pause")
def pause(day_id: int, me: str = Depends(sid)):
    with sandbox.session(me, write=True) as s:
        return student.pause(s, day_id)


@router.post("/session/{day_id}/next")
def advance(day_id: int, me: str = Depends(sid)):
    return write(me, student.advance, day_id)


@router.post("/call/{day_id}/turn")
def call_turn(day_id: int, body: AnswerIn, me: str = Depends(sid)):
    return write(me, student.call_turn, day_id, body.answer)


@router.post("/homework/{day_id}/answer")
def homework_answer(day_id: int, body: AnswerIn, me: str = Depends(sid)):
    return write(me, student.homework_answer, day_id, body.answer)


@router.post("/run/{day_id}/answer")
def run_answer(day_id: int, body: AnswerIn, me: str = Depends(sid)):
    return write(me, student.run_answer, day_id, body.answer)
