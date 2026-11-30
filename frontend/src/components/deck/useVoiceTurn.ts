// The voice loop for one slide: say each frame, listen, hand the words up. No taps in between.
// Silence replays the question, then gives a hint, then rests. A broken mic never counts as an answer.
import { useCallback, useEffect, useRef, useState } from 'react'
import { useLive } from '../../lib/live'
import { speak, stopSpeaking, useRecognizer, type Lang } from '../../lib/speech'
import type { Frame, Slide } from '../../lib/types'

const REPLAY_MS = 30_000
const HINT_MS = 60_000
const REST_MS = 90_000
const MAX_FAILURES = 2
const FATAL = ['not-allowed', 'service-not-allowed', 'audio-capture', 'unsupported']

export type Phase = 'speaking' | 'listening' | 'waiting' | 'resting' | 'no-mic'

export function useVoiceTurn(slide: Slide, auto: boolean, onAnswer: (text: string) => void, onAdvance: () => void) {
  const { meta } = useLive()
  const sarvam = meta?.tts === 'sarvam'
  const [shown, setShown] = useState<{ id: string; frame: Frame }>({ id: slide.id, frame: slide.frames[0] })
  const [phase, setPhase] = useState<Phase>('waiting')
  const run = useRef(0) // bumps to cancel whatever is in progress
  const timers = useRef<number[]>([])
  const failures = useRef(0)
  const latest = useRef({ slide, onAnswer, onAdvance })
  latest.current = { slide, onAnswer, onAdvance }
  const mic = useRef<{ listening: boolean; toggle: () => void; cancel: () => void } | null>(null)
  const wanting = useRef(false) // true while we expect the child to be talking

  const clear = () => {
    timers.current.forEach(window.clearTimeout)
    timers.current = []
  }
  const halt = useCallback(() => {
    run.current += 1
    wanting.current = false
    clear()
    mic.current?.cancel()
    stopSpeaking()
  }, [])

  const say = useCallback((frame: Frame, token: number) => new Promise<boolean>((resolve) => {
    if (token !== run.current) return resolve(false)
    setShown({ id: latest.current.slide.id, frame })
    let finished = false
    const done = () => {
      if (finished) return
      finished = true
      window.setTimeout(() => resolve(token === run.current), 350)
    }
    // Some browser voices never report the end, so time out as well.
    timers.current.push(window.setTimeout(done, 3000 + frame.text.length * 110))
    speak(frame.text, frame.lang as Lang, sarvam, done)
  }), [sarvam])

  const open = () => {
    wanting.current = true
    setPhase('listening')
    if (!mic.current?.listening) mic.current?.toggle()
  }

  /** Listen, with the silence ladder: 30 s replay, 60 s hint, 90 s rest. */
  const listen = useCallback((token: number) => {
    if (token !== run.current) return
    clear()
    const interrupt = async (frames: Frame[]) => {
      wanting.current = false
      mic.current?.cancel()
      setPhase('speaking')
      for (const f of frames) if (!(await say(f, token))) return
      open()
    }
    const question = () => latest.current.slide.frames.at(-1)!
    timers.current.push(
      window.setTimeout(() => interrupt([question()]), REPLAY_MS),
      window.setTimeout(() => interrupt(latest.current.slide.hint ? [latest.current.slide.hint, question()] : [question()]), HINT_MS),
      window.setTimeout(() => {
        wanting.current = false
        mic.current?.cancel()
        setPhase('resting')
      }, REST_MS),
    )
    open()
  }, [say])

  const play = useCallback(async () => {
    halt()
    const token = run.current
    setPhase('speaking')
    for (const frame of latest.current.slide.frames) if (!(await say(frame, token))) return
    if (latest.current.slide.advance) latest.current.onAdvance()
    else if (latest.current.slide.listen) listen(token)
  }, [halt, say, listen])

  const heardNothing = (code: string | null) => {
    if (!wanting.current) return
    const token = run.current
    if (code && code !== 'no-speech' && code !== 'aborted') failures.current += 1
    if ((code && FATAL.includes(code)) || failures.current >= MAX_FAILURES) {
      wanting.current = false
      clear()
      setPhase('no-mic')
      return
    }
    // Plain silence: keep the ear open until the ladder says otherwise.
    timers.current.push(window.setTimeout(() => token === run.current && wanting.current && open(), 400))
  }

  const answer = useCallback((text: string) => {
    halt()
    failures.current = 0
    setPhase('waiting')
    latest.current.onAnswer(text)
  }, [halt])

  const recognizer = useRecognizer(slide.listen?.lang ?? 'en-IN', answer, heardNothing)
  mic.current = recognizer

  // A new slide starts itself. Refetches of the same slide don't.
  useEffect(() => {
    if (auto) play()
    return halt
  }, [slide.id, auto, play, halt])

  /** The one big button: replay while resting, otherwise start or stop listening. */
  const tapMic = () => {
    if (recognizer.listening) return recognizer.toggle()
    halt()
    failures.current = 0
    if (slide.listen) listen(run.current)
    else play()
  }

  return {
    // Before it has spoken (or in a quiet demo phone) a slide rests on its last frame: the question.
    frame: shown.id === slide.id ? shown.frame : slide.frames[auto ? 0 : slide.frames.length - 1],
    phase, heard: recognizer.heard, listening: recognizer.listening, error: recognizer.error,
    play, answer, tapMic,
  }
}
