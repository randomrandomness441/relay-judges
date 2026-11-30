// The voice app: it speaks first, listens, and changes the screen by what it hears.
// One tap wakes it (browsers need that for sound and mic). After that, talk.
import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import Scene from '../../components/deck/Scene'
import { Mic } from '../../components/Icons'
import { Loading } from '../../components/States'
import { DEMO } from '../../lib/demoFlag'
import { useAction, useData, useLive } from '../../lib/live'
import { speak, stopSpeaking, useRecognizer } from '../../lib/speech'
import { consent, home, respond, type Report, type View } from './brain'

const REST_MS = 25_000
const FATAL = ['not-allowed', 'service-not-allowed', 'audio-capture', 'unsupported', 'network']
type Mood = 'asleep' | 'speaking' | 'listening' | 'resting' | 'no-mic'

const stored = (key: string) => {
  try { return window.localStorage.getItem(key) } catch { return null }
}
const store = (key: string, value: string) => {
  try { window.localStorage.setItem(key, value) } catch { /* private window */ }
}

export default function VoiceApp() {
  const { id = '' } = useParams()
  const { data, error } = useData<Report>(`/app/${id}/report`)
  if (!data) return <Loading error={error} />
  return <Companion key={id} id={id} report={data} />
}

function Companion({ id, report }: { id: string; report: Report }) {
  const navigate = useNavigate()
  const { meta } = useLive()
  const { act, error } = useAction()
  const [screen, setScreen] = useState<View | null>(null)
  const [mood, setMood] = useState<Mood>('asleep')
  const turn = useRef(0)
  const timers = useRef<number[]>([])
  const latest = useRef({ screen, report })
  latest.current = { screen, report }
  const mic = useRef<{ listening: boolean; toggle: () => void; cancel: () => void } | null>(null)
  const waiting = useRef(false)

  const halt = useCallback(() => {
    turn.current += 1
    waiting.current = false
    timers.current.forEach(window.clearTimeout)
    timers.current = []
    mic.current?.cancel()
    stopSpeaking()
  }, [])
  useEffect(() => halt, [halt])

  const open = () => {
    waiting.current = true
    setMood('listening')
    if (!mic.current?.listening) mic.current?.toggle()
  }
  const listen = () => {
    const token = turn.current
    open()
    timers.current.push(window.setTimeout(() => {
      if (token !== turn.current) return
      halt()
      setMood('resting')
    }, REST_MS))
  }

  const show = (next: View) => {
    halt()
    const token = turn.current
    setScreen(next)
    setMood('speaking')
    let spoken = false
    const then = () => {
      if (spoken || token !== turn.current) return
      spoken = true
      if (next.place === 'bye' || next.missed >= 2) return setMood('resting')
      timers.current.push(window.setTimeout(() => token === turn.current && listen(), 300))
    }
    timers.current.push(window.setTimeout(then, 4000 + next.say.length * 120))
    speak(next.say, 'hi-IN', meta?.tts === 'sarvam', then)
  }

  const startLesson = async () => {
    halt()
    const out = await act<{ state: string }>('/session/start', { student_id: id })
    if (!out) return
    try { window.sessionStorage.setItem('relay-app', id) } catch { /* fine */ }
    navigate(`/student/${id}/run`)
  }

  const heard = (said: string) => {
    const now = latest.current.screen
    if (!now) return
    const next = respond(now, said, latest.current.report)
    if (next === 'learn') return void startLesson()
    if (now.pending === 'consent' && next.place === 'home' && next.pending !== 'consent') store(`relay-consent-${id}`, 'yes')
    show(next)
  }
  const nothing = (code: string | null) => {
    if (!waiting.current) return
    if (code && FATAL.includes(code)) {
      halt()
      return setMood('no-mic')
    }
    const token = turn.current
    timers.current.push(window.setTimeout(() => token === turn.current && waiting.current && open(), 400))
  }
  const recognizer = useRecognizer('hi-IN', heard, nothing)
  mic.current = recognizer

  const wake = () => {
    if (mood === 'listening') return recognizer.toggle()
    if (!screen || screen.place === 'bye') {
      return show(stored(`relay-consent-${id}`) ? home(report) : consent(report))
    }
    halt()
    listen()
  }

  const place = screen?.place ?? 'home'
  const fact = screen?.fact
  return (
    <div className={`va va-${mood}`}>
      <header>
        {place === 'today' || place === 'week'
          ? <button className="va-back" onClick={() => show(home(report, false))} aria-label="Back to home">‹</button>
          : <span />}
        <span className="va-place">{{ home: 'घर', today: 'आज', week: 'यह हफ्ता', bye: 'नमस्ते' }[place]}</span>
        <span className="va-avatar" aria-label={report.name}>{report.name[0]}</span>
      </header>

      <main>
        {place === 'today' && fact && <div className="va-card" key={fact.concept_id + screen?.say}><Scene picture={fact.scene} /></div>}
        {place === 'week' && (
          <div className="va-card va-week">
            <ol>
              {report.week.map((d) => (
                <li key={d.day} className={d.done ? 'done' : d.today ? 'today' : ''}>
                  <span>{d.done ? '🌿' : d.today ? '🌱' : '·'}</span><small>{d.day}</small>
                </li>
              ))}
            </ol>
            <b>{report.done_days}</b><small>दिन पढ़ाई</small>
          </div>
        )}

        <button className="va-orb" onClick={wake} aria-label={screen ? 'Speak' : 'Start'}>
          <i /><i /><i />
          <span>{mood === 'asleep' ? 'छूइए' : <Mic size={42} stroke={2} />}</span>
        </button>
        <div className="va-status" role="status">
          {recognizer.heard ? `“${recognizer.heard}”`
            : { asleep: `${report.name} का साथी`, speaking: 'सुनिए…', listening: 'बोलिए, मैं सुन रहा हूँ', resting: 'बोलने के लिए छूइए', 'no-mic': 'माइक नहीं चल रहा' }[mood]}
        </div>
        {screen && <p className="va-say" aria-live="polite">{screen.say}</p>}
        {(error || (mood === 'no-mic' && recognizer.error)) && <p className="va-error" role="alert">{error ?? recognizer.error}</p>}
        {screen && place !== 'bye' && (DEMO || mood === 'no-mic') && <Fallback pending={screen.pending} onSay={heard} />}
      </main>
    </div>
  )
}

/** For a broken mic, or a judge without Hindi: tap or type the same words. */
function Fallback({ pending, onSay }: { pending: View['pending']; onSay: (said: string) => void }) {
  const [typed, setTyped] = useState('')
  const chips = pending === 'consent' ? ['हाँ', 'ना'] : ['हाँ', 'ना', 'आज कैसा रहा', 'कहाँ दिक्कत हुई', 'क्या पढ़ाया', 'हफ्ता', 'पढ़ाई शुरू', 'वापस', 'बंद करो']
  const send = (e: FormEvent) => {
    e.preventDefault()
    if (typed.trim()) onSay(typed.trim())
    setTyped('')
  }
  return (
    <div className="va-fallback">
      {chips.map((c) => <button key={c} onClick={() => onSay(c)}>{c}</button>)}
      <form onSubmit={send}><input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="or type" aria-label="Type what you would say" /></form>
    </div>
  )
}
