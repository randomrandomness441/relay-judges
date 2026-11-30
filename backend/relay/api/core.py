from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlmodel import select

from .. import config
from .. import models as M
from .. import sandbox
from ..providers import chat, llm, speech
from ..world import SCHOOL_NAME
from .deps import sid

router = APIRouter(prefix="/api")


@router.get("/meta")
def app_meta(me: str = Depends(sid)):
    with sandbox.session(me) as s:
        students = s.exec(select(M.Student).order_by(M.Student.section_id, M.Student.roll)).all()
        guardians = {g.student_id: g for g in s.exec(select(M.Guardian))}
        return {"ai_mode": llm.ai_mode(), "tts": speech.provider(), "voice_ai": chat.available(), "live_url": config.live_url(), "school": SCHOOL_NAME,
                "teachers": [t.model_dump() for t in s.exec(select(M.Teacher))],
                "students": [{"id": x.id, "name": x.name, "section": x.section_id, "guardian_id": guardians[x.id].id,
                              "guardian": f"{guardians[x.id].relation} · {guardians[x.id].name}"} for x in students]}


@router.get("/health")
def health():
    return {"ok": True}


@router.get("/sync")
def sync(since: int = 0, me: str = Depends(sid)):
    with sandbox.session(me) as s:
        meta = s.get(M.SandboxMeta, 1)
        return {"version": meta.version, "changed": meta.version != since, "clock": meta.clock,
                "scenario": meta.scenario, "scene": meta.scene}


class SpeakIn(BaseModel):
    text: str = Field(min_length=1, max_length=speech.MAX_CHARS)
    lang: str = Field(default="hi-IN", pattern="^(hi|en)-IN$")


@router.post("/tts")
def tts(body: SpeakIn):
    audio = speech.synthesise(body.text, body.lang)
    if audio is None:
        raise HTTPException(404, "Server voice unavailable; use the browser voice.")
    return Response(audio, media_type="audio/wav")
