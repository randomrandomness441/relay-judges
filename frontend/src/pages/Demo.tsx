// Guided demo: three live phones on one sandbox, driven scene by scene.
import { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router-dom'
import ModeBadge from '../components/ModeBadge'
import { ErrorLine, Loading } from '../components/States'
import { SCENARIOS, clockLabel } from '../lib/demo'
import { useAction, useData } from '../lib/live'

interface Phone { key: 'teacher' | 'student' | 'parent'; role: string; where: string; route: string }
interface DemoState {
  scene: number; labels: string[]; kicker: string; headline: string; narration: string; done: boolean
  scenario: string; active: Phone['key'] | 'all'; clock: string; phones: Phone[]
}

const PHONE_W = 390
const PHONE_H = 844

function useViewport() {
  const read = () => ({ w: window.innerWidth, h: window.innerHeight })
  const [size, setSize] = useState(read)
  useEffect(() => {
    const on = () => setSize(read())
    window.addEventListener('resize', on)
    return () => window.removeEventListener('resize', on)
  }, [])
  return size
}

export default function Demo() {
  const { data, error } = useData<DemoState>('/demo/state')
  const { act, busy, error: actionError } = useAction()
  const { w, h } = useViewport()
  const narrow = w < 900
  const [tab, setTab] = useState<Phone['key']>('teacher')
  const [trying, setTrying] = useState(false)
  const frames = useRef<Record<string, HTMLIFrameElement | null>>({})
  const timeline = useRef<HTMLElement>(null)

  useEffect(() => {
    if (data && data.active !== 'all') setTab(data.active)
    setTrying(false)
  }, [data?.scene, data?.active])

  useEffect(() => {
    const bar = timeline.current
    const step = bar?.querySelector<HTMLElement>('[aria-current]')
    if (bar && step) bar.scrollLeft = step.offsetLeft - bar.clientWidth / 2
  }, [data?.scene])

  if (!data) return <Loading error={error} />
  const last = data.labels.length - 1
  // Fit the phones between the header and the narrator card.
  const scale = narrow
    ? Math.min(1, (w - 32) / PHONE_W)
    : Math.max(0.42, Math.min(0.8, (h - 328) / PHONE_H, (w - 140) / (3 * PHONE_W)))
  const go = (scene: number) => act('/demo/scene', { scene })
  const next = () => {
    if (!data.done) return act('/demo/play')
    if (data.scene === last) return act('/demo/reset')
    return go(data.scene + 1)
  }
  const nextLabel = busy ? 'Working…' : !data.done ? 'Play this scene ▶' : data.scene === last ? 'Start again' : 'Next →'
  const tryIt = () => {
    const key = data.active === 'all' ? 'teacher' : data.active
    setTab(key)
    setTrying(true)
    frames.current[key]?.focus()
    frames.current[key]?.scrollIntoView({ block: 'nearest', behavior: 'smooth' })
  }

  return (
    <div className="demo">
      <header className="demo-head">
        <div className="demo-wrap demo-top">
          <div className="demo-brand"><Link to="/classic">Relay</Link><span>What's taught in class, carried home.</span></div>
          <div className="demo-controls">
            <ModeBadge />
            <span className="demo-clock">{clockLabel(data.clock)}</span>
            <label>Scenario
              <select value={data.scenario} disabled={busy} onChange={(e) => act('/demo/scenario', { scenario: e.target.value })}>
                {SCENARIOS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
              </select>
            </label>
            <button disabled={busy} onClick={() => act('/demo/reset')}>Reset</button>
          </div>
        </div>
        <nav ref={timeline} className="demo-wrap demo-timeline" aria-label="Scenes">
          {data.labels.map((label, i) => (
            <button key={label} disabled={busy} aria-current={i === data.scene ? 'step' : undefined}
              className={i < data.scene ? 'past' : ''} onClick={() => go(i)}>{label}</button>
          ))}
        </nav>
      </header>

      <main className="demo-wrap demo-main">
        {narrow && (
          <div className="demo-tabs" role="tablist">
            {data.phones.map((p) => (
              <button key={p.key} role="tab" aria-selected={tab === p.key} onClick={() => setTab(p.key)}>{p.role}</button>
            ))}
          </div>
        )}
        <div className="demo-phones">
          {data.phones.map((p) => {
            const active = data.active === 'all' || data.active === p.key
            return (
              <section key={p.key} className={`demo-phone${active ? ' active' : ''}${trying && active ? ' trying' : ''}`}
                style={{ width: PHONE_W * scale, display: narrow && tab !== p.key ? 'none' : undefined }}>
                <div className="demo-label"><b>{p.role}</b><span>{p.where}</span></div>
                <div className="demo-screen" style={{ width: PHONE_W * scale, height: PHONE_H * scale }}>
                  <PhoneFrame route={p.route} title={`${p.role} phone`} scale={scale}
                    register={(el) => { frames.current[p.key] = el }} />
                </div>
              </section>
            )
          })}
        </div>
      </main>

      <section className="demo-narrator" aria-live="polite">
        <div className="demo-wrap">
          <div className="demo-story">
            <div className="demo-kicker">{data.kicker}</div>
            <h1>{data.headline}</h1>
            <p>{trying ? 'Tap inside the highlighted phone. Every step has "Use sample answer". Then continue here.' : data.narration}</p>
            <ErrorLine error={actionError} />
          </div>
          <div className="demo-buttons">
            <button disabled={busy || data.scene === 0} onClick={() => go(data.scene - 1)}>← Back</button>
            <button onClick={tryIt}>Try it yourself</button>
            <button className="primary" disabled={busy} onClick={next}>{nextLabel}</button>
          </div>
        </div>
      </section>
    </div>
  )
}

/** An iframe running the real app. Route changes are sent as messages so the phone never reloads. */
function PhoneFrame({ route, title, scale, register }: {
  route: string; title: string; scale: number; register: (el: HTMLIFrameElement | null) => void
}) {
  const ref = useRef<HTMLIFrameElement>(null)
  const [initial] = useState(route)
  const send = useCallback(() => {
    ref.current?.contentWindow?.postMessage({ relayNavigate: route }, window.location.origin)
  }, [route])
  useEffect(() => {
    send()
  }, [send])
  useEffect(() => {
    // The phone says hello once its app is listening.
    const hello = (e: MessageEvent) => e.source === ref.current?.contentWindow && e.data?.relayReady && send()
    window.addEventListener('message', hello)
    return () => window.removeEventListener('message', hello)
  }, [send])
  return (
    <iframe ref={(el) => { ref.current = el; register(el) }} src={initial} title={title} allow="microphone; autoplay"
      width={PHONE_W} height={PHONE_H} style={{ transform: `scale(${scale})` }} />
  )
}
