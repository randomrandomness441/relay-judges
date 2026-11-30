// Demo controls on every page: clock, scenario, reset.
import { useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAction, useLive } from '../lib/live'
import { CLOCKS, SCENARIOS, clockKey } from '../lib/demo'
import { Sliders } from './Icons'
import ModeBadge from './ModeBadge'

export default function DemoDrawer() {
  const [open, setOpen] = useState(false)
  const { sync } = useLive()
  const { act, busy, error } = useAction()
  const demo = useLocation().pathname === '/demo' // the stage has its own header controls
  if (demo) return null

  return (
    <>
      <button className="drawer-tab" onClick={() => setOpen(!open)} aria-expanded={open} aria-label="Demo controls">
        <Sliders />
      </button>
      {open && (
        <aside className="drawer" aria-label="Demo controls">
          <div className="drawer-head">
            <b>Demo controls</b>
            <button onClick={() => setOpen(false)}>Close</button>
          </div>
          <ModeBadge />
          <fieldset>
            <legend>Clock · Monday 30 Nov</legend>
            <div className="drawer-grid">
              {CLOCKS.map(([key, label]) => (
                <button key={key} disabled={busy} aria-pressed={clockKey(sync?.clock) === key}
                  onClick={() => act('/demo/clock', { clock: key })}>{label}</button>
              ))}
            </div>
          </fieldset>
          <label>
            Scenario (restarts the demo)
            <select value={sync?.scenario ?? 'normal'} disabled={busy} onChange={(e) => act('/demo/scenario', { scenario: e.target.value })}>
              {SCENARIOS.map(([key, label]) => <option key={key} value={key}>{label}</option>)}
            </select>
          </label>
          <button className="drawer-reset" disabled={busy} onClick={() => act('/demo/reset')}>Reset demo</button>
          {error && <div className="error-line" role="alert">{error}</div>}
          <nav><Link to="/classic" onClick={() => setOpen(false)}>Home</Link><Link to="/demo" onClick={() => setOpen(false)}>Guided demo</Link></nav>
        </aside>
      )}
    </>
  )
}
