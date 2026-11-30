// Pieces shared by the voice screens: the talk loop, round buttons and the picture card.
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { useNavigate } from 'react-router-dom'
import { useLive } from '../../lib/live'
import { prepare, speak, stopSpeaking, useRecognizer } from '../../lib/speech'

const REST_MS = 25_000
const FATAL = ['not-allowed', 'service-not-allowed', 'audio-capture', 'unsupported'] // a network blip is retried
export type Mood = 'idle' | 'speaking' | 'listening' | 'no-mic'

// Said while Relay is talking, these stop it. Other words are ignored, because the mic also hears Relay itself.
const STOP_WORDS = ['रुकिए', 'रुकिये', 'रुको', 'रुकें', 'रुक', 'सुनिए', 'सुनिये', 'सुनो', 'सर', 'एक सवाल', 'वेट', 'स्टॉप', 'स्टाप', 'स्टोप',
  'बस', 'चुप', 'wait', 'stop', 'sir']
const plain = (text: string) => ` ${text.toLowerCase().replace(/[.,!?।'"“”:]/g, ' ').replace(/\s+/g, ' ').trim()} `
/** Where a stop word starts in what was heard, skipping words that Relay's own line contains. */
function stopAt(heard: string, line: string) {
  const said = plain(heard)
  const own = plain(line)
  const found = STOP_WORDS.filter((w) => !own.includes(` ${w} `)).map((w) => said.indexOf(` ${w} `)).filter((i) => i >= 0)
  return found.length ? Math.min(...found) : -1
}

/** Say a line, then listen for the reply. Anything started earlier is dropped first. */
export function useTalk(onHeard: (said: string) => void, silenceMs?: number) {
  const { meta } = useLive()
  const [mood, setMood] = useState<Mood>('idle')
  const [broken, setBroken] = useState(false) // once the mic fails, tap choices stay on screen
  const turn = useRef(0)
  const waiting = useRef(false)
  const timers = useRef<number[]>([])
  const mic = useRef<{ heard: string; toggle: () => void; cancel: () => void; active: () => boolean } | null>(null)
  const later = (ms: number, fn: () => void) => {
    const token = turn.current
    timers.current.push(window.setTimeout(() => token === turn.current && fn(), ms))
  }

  const watch = useRef<{ toggle: () => void; cancel: () => void; active: () => boolean } | null>(null)
  const speaking = useRef('') // the line being spoken, while it can be interrupted
  const cut = useRef(false) // a stop word was heard

  const halt = useCallback(() => {
    speaking.current = ''
    cut.current = false
    watch.current?.cancel()
    turn.current += 1
    waiting.current = false
    timers.current.forEach(window.clearTimeout)
    timers.current = []
    mic.current?.cancel()
    stopSpeaking()
    setMood('idle')
  }, [])
  useEffect(() => halt, [halt])

  const open = () => {
    waiting.current = true
    setMood('listening')
    if (!mic.current?.active()) mic.current?.toggle()
  }
  /** Close the microphone and use what was said. */
  const finish = () => { if (mic.current?.active()) mic.current.toggle() }
  /** The end of a quiet wait. Someone who has started speaking is heard out, never dropped. */
  const rest = () => (mic.current?.heard ? finish() : halt())
  const listen = () => {
    halt()
    open()
    later(REST_MS, rest)
  }
  const say = (text: string, then: 'listen' | (() => void) | null = 'listen') => {
    halt()
    const token = turn.current
    setMood('speaking')
    let over = false
    const next = () => {
      if (over || token !== turn.current) return
      over = true
      speaking.current = ''
      watch.current?.cancel()
      setMood('idle')
      if (then === 'listen') later(300, () => { open(); later(REST_MS, rest) })
      else if (then) later(500, then)
    }
    later(4000 + text.length * 120, next) // in case the browser never reports the end
    speak(text, 'hi-IN', meta?.tts === 'sarvam', next)
    speaking.current = text
    later(250, () => speaking.current && !watch.current?.active() && watch.current?.toggle())
  }

  const recognizer = useRecognizer('hi-IN', (said) => { waiting.current = false; onHeard(said) }, (code) => {
    if (!waiting.current) return
    if (code && FATAL.includes(code)) {
      halt()
      setBroken(true)
      return setMood('no-mic')
    }
    later(400, () => waiting.current && open())
  }, silenceMs)
  mic.current = recognizer

  // A second ear, open only while Relay talks.
  const watcher = useRecognizer('hi-IN', (said) => {
    if (cut.current) {
      cut.current = false
      const rest = plain(said).slice(Math.max(0, stopAt(said, ''))).trim()
      if (rest.split(' ').length > 2) return onHeard(rest)
      return listen()
    }
    if (speaking.current) later(200, () => speaking.current && watch.current?.toggle())
  }, (code) => {
    if (cut.current) { cut.current = false; return listen() }
    if (speaking.current && !(code && FATAL.includes(code))) later(200, () => speaking.current && watch.current?.toggle())
  }, 1500, true)
  watch.current = watcher

  useEffect(() => {
    if (!speaking.current || !watcher.heard || stopAt(watcher.heard, speaking.current) < 0) return
    // Stop talking, but keep this ear open for the rest of the sentence.
    speaking.current = ''
    cut.current = true
    turn.current += 1
    timers.current.forEach(window.clearTimeout)
    timers.current = []
    stopSpeaking()
    setMood('listening')
  }, [watcher.heard])

  const ready = (lines: string[]) => { if (meta?.tts === 'sarvam') prepare(lines) }

  const heard = recognizer.heard || (mood === 'listening' ? watcher.heard : '')
  return { mood, broken, heard, say, listen, finish, halt, ready }
}

export const Halo = ({ small }: { small?: boolean }) => <div className={`h-halo${small ? ' small' : ''}`} aria-hidden="true" />

const ICONS = {
  phone: 'M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2',
  end: 'M6 6l12 12M18 6 6 18',
  mic: 'M9 6a3 3 0 0 1 6 0v5a3 3 0 0 1-6 0zM5 11a7 7 0 0 0 14 0M12 18v3',
  stop: 'M8 8h8v8H8z',
  home: 'M4 11l8-7 8 7M6 10v10h12V10',
  send: 'M5 12.5l4.5 4.5L19 7.5',
  again: 'M4 12a8 8 0 1 0 2.5-5.8M4 4v4h4',
}

export function Round({ color, icon, label, onClick, disabled }: {
  color: 'green' | 'red' | 'blue' | 'grey'; icon: keyof typeof ICONS; label: string; onClick: () => void; disabled?: boolean
}) {
  return (
    <button className={`h-round ${color}`} onClick={onClick} aria-label={label} disabled={disabled}>
      <svg viewBox="0 0 24 24"><path d={ICONS[icon]} /></svg>
    </button>
  )
}

export function Phone({ mood, left, title, right, children }: {
  mood: Mood; left?: ReactNode; title: ReactNode; right?: ReactNode; children: ReactNode
}) {
  const { meta } = useLive()
  return (
    <div className={`h ${mood}`} translate="no">
      <header><span>{left}</span><span className="h-who">{title}</span><span>{right}</span></header>
      {meta && meta.voice_ai === false && (
        <p className="h-nokey" role="note">
          API key not set: only basic commands work here.{' '}
          {meta.live_url ? <>For all features, use the live link: <a href={meta.live_url} target="_blank" rel="noreferrer">{meta.live_url}</a></>
            : 'For all features, use the live link.'}
        </p>
      )}
      {children}
    </div>
  )
}

/** The one way out is the red button. Closing leaves a quiet screen; a tap opens it again. */
export function Closable({ children }: { children: (close: () => void) => ReactNode }) {
  const [closed, setClosed] = useState(false)
  if (!closed) return <>{children(() => setClosed(true))}</>
  return (
    <Phone mood="idle" title="">
      <button className="h-body h-closed" onClick={() => setClosed(false)}>
        <Halo />
        <span>बंद है</span>
        <small>खोलने के लिए छूइए</small>
      </button>
      <div className="h-bar"><HomeButton /></div>
    </Phone>
  )
}

export const CloseButton = ({ onClick }: { onClick: () => void }) => <Round color="red" icon="end" label="Close" onClick={onClick} />

/** Back to the first screen, where a shared phone is handed to someone else. */
export function HomeButton({ onClick }: { onClick?: () => void }) {
  const navigate = useNavigate()
  return <Round color="grey" icon="home" label="Home" onClick={() => { onClick?.(); navigate('/relay') }} />
}
