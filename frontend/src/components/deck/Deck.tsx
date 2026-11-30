// The whole lesson as one voice-first slide at a time: picture, spoken line, listen, next slide.
import { useEffect, useState, type FormEvent } from 'react'
import { PauseButton } from '../../pages/student/shared'
import { DEMO } from '../../lib/demoFlag'
import { useAction } from '../../lib/live'
import { canListen, embedded } from '../../lib/speech'
import type { Pick, Session, Slide } from '../../lib/types'
import { Mic, Speaker } from '../Icons'
import { ErrorLine } from '../States'
import Scene from './Scene'
import { useVoiceTurn } from './useVoiceTurn'

const LEGS = { leg1: 'Baat-cheet', leg2: "Ma'am's homework", leg3: 'Relay Run' } as const
const ANSWER = { leg1: 'call', leg2: 'homework', leg3: 'run' } as const
const MOOD = { ask: '', hint: 'hint', correct: 'right', reward: 'right', fix: 'fix', say_english: 'english' } as const
const STATUS = { speaking: 'Suno…', listening: 'Bolo, main sun raha hoon', waiting: 'Soch raha hoon…', resting: 'Ruk gaye. Mic dabao.', 'no-mic': 'Mic nahi chal raha.' }

export default function Deck({ session, studentId }: { session: Session; studentId: string }) {
  const slide = session.slide!
  const state = session.state as keyof typeof LEGS
  const { act, busy, error } = useAction()
  // Browsers only allow sound and mic after one tap. Demo-stage phones stay quiet.
  const [started, setStarted] = useState(() => !embedded && Boolean((navigator as any).userActivation?.hasBeenActive))
  const sample = session[ANSWER[state]]?.sample ?? ''
  const submit = (answer: string) => act(`/${ANSWER[state]}/${session.day_id}/${state === 'leg1' ? 'turn' : 'answer'}`, { answer })
  const advance = () => act(`/session/${session.day_id}/next`)
  const turn = useVoiceTurn(slide, started, submit, advance)
  const { frame, phase } = turn
  const stuck = phase === 'no-mic' || !canListen
  const choices = slide.choices && !slide.advance && (stuck || DEMO || embedded) ? slide.choices : null

  return (
    <div className={`screen s deck ${MOOD[frame.purpose]}`}>
      <header className="s-head col">
        <div className="s-row">
          <PauseButton dayId={session.day_id} studentId={studentId} />
          <h1>{LEGS[state]}</h1>
          {session.run && <span className="s-count">{session.run.batons} BATONS</span>}
        </div>
        {slide.progress && (
          <div className="s-track" aria-label={`${slide.progress.done} of ${slide.progress.total} done`}>
            {Array.from({ length: slide.progress.total }, (_, i) => <span key={i} className={i < slide.progress!.done ? 'done' : i === slide.progress!.done ? 'now' : ''} />)}
          </div>
        )}
      </header>
      <main>
        <div className="deck-picture" key={`${slide.id}:${frame.purpose}`}>
          <Scene picture={frame.scene} />
          {frame.purpose === 'correct' && <span className="deck-badge">✓</span>}
        </div>
        <p className="deck-caption" aria-live="polite">{frame.caption}</p>
        {slide.words.length > 0 && <div className="deck-words">{slide.words.map((w) => <b key={w}>{w}</b>)}</div>}

        {!started && !embedded ? (
          <button className="s-cta deck-start" onClick={() => setStarted(true)}><Speaker size={22} />Shuru karein</button>
        ) : (
          <div className="deck-voice">
            {choices && (
              <div className="deck-choices">
                {choices.map((c, i) => <button key={c} disabled={busy} onClick={() => turn.answer(c)}><span>{'ABC'[i]}</span>{c}</button>)}
              </div>
            )}
            {!slide.advance && (
              <div className="deck-controls">
                <button className="deck-replay" onClick={turn.play} aria-label="Hear it again"><Speaker size={24} /></button>
                <button className={`deck-mic${turn.listening ? ' listening' : ''}`} onClick={turn.tapMic} disabled={busy || !canListen}
                  aria-label={turn.listening ? 'Stop listening' : 'Speak'} aria-pressed={turn.listening}>
                  <Mic size={40} stroke={2.1} fill="#FFFFFF" />
                </button>
              </div>
            )}
            <div className="deck-status" role="status">
              {turn.heard ? `"${turn.heard}"` : busy ? STATUS.waiting : slide.advance ? '' : STATUS[phase]}
            </div>
            {stuck && turn.error && <div className="voice-error" role="alert">{turn.error}</div>}
          </div>
        )}
        <ErrorLine error={error} />
        {error && slide.advance && <button className="s-cta" disabled={busy} onClick={advance}>Aage →</button>}
        {(DEMO || embedded) && <DemoTools slide={slide} sample={sample} busy={busy} pick={session.run?.pick ?? null}
          onSample={turn.answer} onAdvance={advance} />}
      </main>
    </div>
  )
}

/** For judges without a mic or Hindi: a sample answer, a text box and why this question was chosen. */
function DemoTools({ slide, sample, busy, pick, onSample, onAdvance }: {
  slide: Slide; sample: string; busy: boolean; pick: { options: number; top: Pick[] } | null
  onSample: (text: string) => void; onAdvance: () => void
}) {
  const [typed, setTyped] = useState('')
  useEffect(() => setTyped(''), [slide.id])
  const send = (e: FormEvent) => {
    e.preventDefault()
    if (typed.trim() && !busy) onSample(typed.trim())
  }
  return (
    <section className="deck-demo" aria-label="Demo tools">
      {slide.advance ? (
        <button className="voice-sample" disabled={busy} onClick={onAdvance}>Next slide</button>
      ) : (
        <>
          <button className="voice-sample" disabled={busy || !sample} onClick={() => onSample(sample)}>Use sample answer</button>
          <form className="voice-type" onSubmit={send}>
            <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="or type here" aria-label="Type your answer" maxLength={500} />
            <button type="submit" disabled={busy || !typed.trim()}>Send</button>
          </form>
        </>
      )}
      {pick && (
        <table>
          <caption>Why this question: best score of {pick.options}</caption>
          <thead><tr><th>Topic · step</th><th>P</th><th>Fit</th><th>Miss</th><th>Due</th><th>Seen</th><th>Score</th></tr></thead>
          <tbody>
            {pick.top.map((p) => (
              <tr key={`${p.concept_id}${p.rung}`}>
                <td>{p.concept_id.split('.').pop()} · {p.rung}</td><td>{Math.round(p.p * 100)}%</td><td>{p.fit.toFixed(2)}</td>
                <td>{p.mistake}</td><td>{p.due}</td><td>{p.seen}</td><td>{p.score.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </section>
  )
}
