// The child's lesson. It draws while it speaks, listens, and the server's teaching rules pick what comes next.
import { useEffect, useRef, useState } from 'react'
import { useParams, useSearchParams } from 'react-router-dom'
import { Loading } from '../../components/States'
import { DEMO } from '../../lib/demoFlag'
import { useAction, useData } from '../../lib/live'
import Picture, { type Spec } from './Picture'
import { Closable, CloseButton, Halo, HomeButton, Phone, Round, useTalk } from './shared'
import { ChildMenu } from './Menu'

type Subject = 'sci' | 'math'

interface Frame { say: string; pic: Spec }
interface View {
  name: string; topic: string; started: boolean; turn: number; done: boolean; stopped: boolean; learnt: boolean
  recalled: boolean | null; dots: string[]
  slide: { id: string; intro: Frame[]; say: string; pic: Spec; options: string[] } | null
  feedback: { kind: 'good' | 'fix' | 'hint'; frames: Frame[] } | null
  hold?: boolean // the teacher is waiting for another doubt, so the question is not repeated yet
  trail: { kind: string; idea: string; said: string; why: string }[]
}
/** What the teacher decided to do with what the child said. */
interface Turn { action: 'lesson' | 'stop' | 'close' | 'repeat' | 'unclear'; say: string; lesson?: View }

function ending(v: View) {
  if (v.recalled !== null && v.recalled !== undefined) {
    return v.recalled ? 'कल की बात आज भी याद है। शाबाश!' : 'कोई बात नहीं, इसे एक बार और करेंगे।'
  }
  if (v.stopped) return 'आज इतना काफ़ी है। तुमने कोशिश की, कल आसान तरीके से आगे बढ़ेंगे।'
  return v.learnt ? 'शाबाश! नया सवाल तुमने खुद हल किया।' : 'अच्छी मेहनत! एक बात कल फिर देखेंगे।'
}

export default function Learn() {
  const { id = '' } = useParams()
  return <Closable>{(close) => <Start id={id} close={close} />}</Closable>
}

function Start({ id, close }: { id: string; close: () => void }) {
  const [params] = useSearchParams()
  const asked = params.get('s')
  const sci = useData<View>(`/lesson/${id}?subject=sci`)
  const math = useData<View>(`/lesson/${id}?subject=math`)
  const first = useRef<Subject | null>(null) // decided once, from where the child had got to
  if (!sci.data || !math.data) return <Loading error={sci.error || math.error} />
  first.current ??= asked === 'sci' || asked === 'math' ? asked : sci.data.done && !math.data.done ? 'math' : 'sci'
  return <Lesson key={id} id={id} first={first.current} saved={{ sci: sci.data, math: math.data }} close={close} />
}

/** Science, then maths: ten questions in one sitting. */
function Lesson({ id, first, saved: all, close }: { id: string; first: Subject; saved: Record<Subject, View>; close: () => void }) {
  const { act, busy, error } = useAction()
  const [subject, setSubject] = useState<Subject>(first)
  const saved = all[subject]
  const [view, setView] = useState<View | null>(null) // null until the lesson starts
  const [scene, setScene] = useState<{ frame: Frame; kind: string; asking: boolean } | null>(null)
  const path = `/lesson/${id}`
  const asked = useRef(0) // a reply that arrives after leaving is ignored

  /** Speak each frame while its picture is up, then do what comes next. */
  const play = (frames: Frame[], kind: string, then: () => void) => {
    const [first, ...rest] = frames
    if (!first) return then()
    setScene({ frame: first, kind, asking: false })
    talk.say(first.say, () => play(rest, kind, then))
  }
  const question = (v: View) => {
    const q = v.slide!
    setScene({ frame: { say: q.say, pic: q.pic }, kind: '', asking: true })
    talk.say(q.say)
  }
  const present = (v: View, on: Subject = subject) => {
    // Fetch the teacher's next lines early, so there is less silence between them.
    talk.ready([...(v.slide?.intro.map((f) => f.say) ?? []), ...(v.slide ? [v.slide.say] : [])])
    if (v.done) {
      setScene(null)
      const more = on === 'sci' && !all.math.done && v.recalled == null
      talk.say(ending(v), more ? () => begin('start', 'math') : null)
    } else play(v.slide!.intro, '', () => question(v))
  }
  /** After a doubt: stay quiet and listen; the question comes back when the child is ready. */
  const wait = (frame: Frame) => {
    setScene({ frame, kind: 'hint', asking: true })
    talk.listen()
  }
  const show = (next: View) => {
    setView(next)
    const frames = next.feedback!.frames
    talk.ready(frames.map((f) => f.say))
    play(frames, next.feedback!.kind, () => next.hold ? wait(frames[frames.length - 1]) : present(next))
  }
  /** A tapped choice goes straight to the lesson. */
  const send = async (body: { option: number }) => {
    if (!view || view.done || busy) return
    talk.halt()
    const next = await act<View>(`${path}/answer?subject=${subject}`, body)
    if (next) show(next)
  }
  /** Spoken words go to the teacher, who decides what they mean. */
  const hear = async (said: string) => {
    if (!view || busy) return // a child may still speak after the lesson: something may be wrong
    talk.halt()
    const mine = ++asked.current
    const got = await act<Turn>(`/agent/child/${id}`, { said, subject })
    if (mine !== asked.current) return
    if (!got) return talk.say('आवाज़ ठीक से नहीं पहुँची। एक बार फिर बोलो।')
    if (got.action === 'close') return talk.say(got.say, close)
    if (got.action === 'stop') { // quiet, and waiting
      setScene((s) => s && { ...s, asking: true })
      return talk.listen()
    }
    if (got.action === 'lesson') return show(got.lesson!)
    talk.say(got.say)
  }
  const talk = useTalk((said) => { hear(said) }, 1600)

  const begin = async (what: 'start' | 'recall', on: Subject = subject) => {
    talk.halt()
    const kept = all[on]
    const second = on !== first
    const v = what === 'start' && kept.started && !kept.done && !view ? kept
      : await act<View>(`${path}/${what}?subject=${on}${what === 'start' ? `&greet=true&second=${second}` : ''}`)
    if (!v) return
    setSubject(on)
    setView(v)
    present(v, on)
  }
  /** Practice chosen from the progress screen. */
  const practise = async (concept: string) => {
    talk.halt()
    const next = await act<View>(`/board/child/${id}/practice`, { concept })
    if (!next) return
    setSubject('sci')
    setView(next)
    present(next, 'sci')
  }
  /** The child raises a hand: stop talking and listen. */
  const raise = () => {
    setScene((s) => s && { ...s, asking: true })
    talk.listen()
  }
  // Reached by a tap, the lesson starts by itself. A page opened directly needs one tap first (a browser rule).
  const started = useRef(false)
  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (!started.current && (navigator as any).userActivation?.hasBeenActive && !saved.done) {
        started.current = true
        begin('start')
      }
    }, 300)
    return () => window.clearTimeout(timer)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  const v = view ?? saved
  const drop = () => { asked.current += 1; talk.halt() }

  return (
    <div className="h-wrap">
      <Phone mood={talk.mood} title={v.topic} right={<ChildMenu id={id} onOpen={drop} onPractice={practise} />}>
        <div className="h-dots" aria-label="Progress">{v.dots.map((d, i) => <i key={i} className={view ? d : ''} />)}</div>
        {!view ? (
          <div className="h-body">
            <h1>नमस्ते {saved.name}!</h1>
            <p className="h-line">आज: विज्ञान और गणित, दस सवाल</p>
            <button className="h-start" onClick={() => { started.current = true; begin('start') }} disabled={busy}><Halo />
              <span>{saved.started && !saved.done ? 'आगे बढ़ें' : 'शुरू करें'}</span></button>
          </div>
        ) : scene ? (
          <>
            <button className="h-body h-orbit" onClick={raise} aria-label="Speak">
              <div className={`h-card ${scene.kind}`}><Picture spec={scene.frame.pic} /></div>
              <p className="h-line" aria-live="polite">{scene.frame.say}</p>
            </button>
            <div className="h-heard" role="status">
              {talk.heard || (talk.mood === 'listening' ? 'बोलो, मैं सुन रहा हूँ…' : 'कुछ पूछना हो तो नीला बटन दबाओ')}
            </div>
            {scene.asking && view.slide && (DEMO || talk.broken) && (
              <div className="h-chips">{view.slide.options.map((label, option) =>
                <button key={label} disabled={busy} onClick={() => send({ option })}>“{label}”</button>)}</div>
            )}
            {(DEMO || talk.broken) && (
              <form className="h-type" onSubmit={(e) => {
                e.preventDefault()
                const input = e.currentTarget.elements.namedItem('said') as HTMLInputElement
                if (input.value.trim()) hear(input.value.trim())
                input.value = ''
              }}><input name="said" placeholder="पूछो या जवाब दो" aria-label="Type" /></form>
            )}
          </>
        ) : (
          <div className="h-body">
            <Halo /><h1>{view.stopped ? 'अच्छी कोशिश!' : 'पूरा हुआ 🌟'}</h1><p className="h-line">{ending(view)}</p>
            {DEMO && view.recalled == null && <button className="h-link" onClick={() => begin('recall')}>Demo: next day</button>}
          </div>
        )}
        <div className="h-bar">
          {view && <Round color="blue" icon={talk.mood === 'listening' ? 'stop' : 'mic'} label={talk.mood === 'listening' ? 'Done speaking' : 'Ask'}
            onClick={() => talk.mood === 'listening' ? talk.finish() : raise()} />}
          <HomeButton onClick={drop} />
          {view?.done && !scene && <Round color="blue" icon="again" label="Start again" onClick={() => begin('start')} />}
          <CloseButton onClick={() => { drop(); close() }} />
        </div>
        {error && <p className="h-error" role="alert">{error}</p>}
      </Phone>
      {DEMO && (
        <aside className="h-why">
          <h2>Why this slide?</h2>
          <ul>
            {v.trail.length === 0 && <li>Answer a question to see the choice.</li>}
            {[...v.trail].reverse().map((t, i) => <li key={v.trail.length - i} className={t.kind}><b>{t.idea}{t.said && ` · said “${t.said}”`}</b>{t.why}</li>)}
          </ul>
        </aside>
      )}
    </div>
  )
}
