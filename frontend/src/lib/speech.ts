// Browser speech: Web Speech API for listening and talking. Chrome is the target.
import { useCallback, useEffect, useRef, useState } from 'react'

export type Lang = 'hi-IN' | 'en-IN'

const Recognition: any = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
export const canListen = Boolean(Recognition)
// People answer within a fraction of a second; voice agents commonly wait 0.5-1 s of silence.
// 1.2 s leaves room for a child or parent who pauses mid-sentence.
const SILENCE_MS = 1200

const ERRORS: Record<string, string> = {
  'not-allowed': 'Microphone is blocked. Use the sample answer or type.',
  'service-not-allowed': 'Microphone is blocked. Use the sample answer or type.',
  'audio-capture': 'No microphone found. Use the sample answer or type.',
  network: 'Speech service unreachable. Use the sample answer or type.',
  'no-speech': 'Did not hear anything. Tap and try again.',
}

/** `onEmpty` fires when listening ends with nothing heard, with the browser's error code if any. */
export function useRecognizer(lang: Lang, onDone: (text: string) => void, onEmpty?: (code: string | null) => void,
  silenceMs = SILENCE_MS, overSpeech = false) {
  const [listening, setListening] = useState(false)
  const [heard, setHeard] = useState('')
  const [error, setError] = useState<string | null>(null)
  const rec = useRef<any>(null)
  const done = useRef(onDone)
  done.current = onDone
  const empty = useRef(onEmpty)
  empty.current = onEmpty

  /** Stop listening and throw away whatever was heard. */
  const cancel = useCallback(() => {
    const r = rec.current
    if (!r) return
    rec.current = null
    r.onresult = r.onerror = r.onend = null
    r.abort()
    setListening(false)
    setHeard('')
  }, [])

  useEffect(() => cancel, [cancel])

  const toggle = useCallback(() => {
    if (!Recognition) {
      setError('This browser cannot listen. Use the sample answer or type.')
      empty.current?.('unsupported')
      return
    }
    if (rec.current) {
      rec.current.stop()
      return
    }
    if (!overSpeech) window.speechSynthesis?.cancel()
    const r = new Recognition()
    let text = ''
    let silence = 0
    r.lang = lang
    r.continuous = true
    r.interimResults = true
    r.onresult = (event: any) => {
      text = Array.from(event.results as ArrayLike<any>).map((x) => x[0].transcript).join(' ').trim()
      setHeard(text)
      window.clearTimeout(silence)
      silence = window.setTimeout(() => r.stop(), silenceMs)
    }
    let code: string | null = null
    r.onerror = (e: any) => {
      code = e.error
      setError(ERRORS[e.error] ?? 'Could not listen. Use the sample answer or type.')
    }
    r.onend = () => {
      window.clearTimeout(silence)
      rec.current = null
      setListening(false)
      setHeard('')
      if (text) done.current(text)
      else empty.current?.(code)
    }
    rec.current = r
    setError(null)
    setListening(true)
    try {
      r.start()
    } catch {
      rec.current = null // the browser is still closing the last one
      setListening(false)
      window.setTimeout(() => empty.current?.(null), 0) // so the caller can try again
    }
  }, [lang, silenceMs, overSpeech])

  /** Whether the microphone is open right now; `listening` is only as fresh as the last render. */
  const active = useCallback(() => Boolean(rec.current), [])

  return { listening, heard, error, toggle, cancel, active }
}

let audio: HTMLAudioElement | null = null
let turn = 0 // bumps on every stop, so a line still loading from the server never plays late

export function stopSpeaking() {
  turn += 1
  window.speechSynthesis?.cancel()
  audio?.pause()
  audio = null
}

function browserSpeak(text: string, lang: Lang, onEnd?: () => void) {
  const synth = window.speechSynthesis
  if (!synth) return onEnd?.()
  const utterance = new SpeechSynthesisUtterance(text)
  utterance.lang = lang
  utterance.voice = synth.getVoices().find((v) => v.lang.replace('_', '-') === lang) ?? null
  utterance.rate = 0.95
  utterance.onend = utterance.onerror = () => onEnd?.()
  synth.speak(utterance)
}

const voiceCache = new Map<string, Promise<Blob>>()
const sentences = (text: string) => (text.match(/[^।?!]+[।?!]*/g) ?? [text]).map((p) => p.trim()).filter(Boolean)

function fetchVoice(text: string, lang: Lang) {
  const key = `${lang}|${text}`
  let voice = voiceCache.get(key)
  if (!voice) {
    voice = fetch('/api/tts', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text, lang }),
    }).then((res) => {
      if (!res.ok) throw new Error('tts failed')
      return res.blob()
    })
    voice.catch(() => voiceCache.delete(key)) // try again next time
    voiceCache.set(key, voice)
  }
  return voice
}

/** Fetch the server voice ahead of time, so there is no gap before the next sentence. */
export function prepare(lines: string[], lang: Lang = 'hi-IN') {
  lines.flatMap(sentences).forEach((part) => void fetchVoice(part, lang))
}

/** Read text aloud. With `sarvam`, try the server voice first and fall back to the browser.
 * The server voice is asked for one sentence at a time, so the first sentence starts sooner. */
export async function speak(text: string, lang: Lang = 'hi-IN', sarvam = false, onEnd?: () => void) {
  stopSpeaking()
  const mine = turn
  if (sarvam) {
    const parts = sentences(text)
    const voices = parts.map((p) => fetchVoice(p, lang))
    voices.forEach((v) => v.catch(() => {})) // handled when its turn comes
    const play = async (index: number): Promise<void> => {
      try {
        const blob = await voices[index]
        if (mine !== turn) return
        audio = new Audio(URL.createObjectURL(blob))
        audio.onended = () => (index + 1 < parts.length ? void play(index + 1) : onEnd?.())
        await audio.play()
      } catch {
        // The browser voice says whatever is left.
        if (mine === turn) browserSpeak(parts.slice(index).join(' '), lang, onEnd)
      }
    }
    return play(0)
  }
  browserSpeak(text, lang, onEnd)
}

export const embedded = window.self !== window.top
