import { Link, useNavigate } from 'react-router-dom'
import { Leaf } from '../../components/Icons'
import { homePath } from '../../lib/demoFlag'
import type { Session } from '../../lib/types'

export default function Result({ session, studentId }: { session: Session; studentId: string }) {
  const result = session.result!
  const navigate = useNavigate()
  return (
    <div className="screen s s-grape">
      <header className="s-result-head">
        <div className="s-mono">RELAY RUN · MON 30 NOV</div>
        <h1>Race finished!</h1>
        <button onClick={() => navigate(homePath(studentId))}>Home</button>
      </header>
      <main style={{ gap: 14, padding: '10px 20px 20px' }}>
        <div className="s-race">
          <i />
          <ol>
            {result.track.map((leg) => (
              <li key={leg.concept_id} title={`${leg.label}: rung ${leg.height} of 4`}>
                <span style={{ background: leg.misses === 0 ? '#2BB673' : '#FFC93C' }}>{leg.weak && !leg.height ? '…' : leg.misses ? leg.misses + 1 : '✓'}</span>
                <small>{leg.kind.toUpperCase()}</small>
                <span className="sr-only">{leg.label}</span>
              </li>
            ))}
          </ol>
          <i />
        </div>
        <div className="s-two">
          <div style={{ background: '#FFC93C' }}><b>{result.batons}</b><span>batons passed</span></div>
          <div style={{ background: '#FF6B5B' }}><b>{result.streak}</b><span>day streak</span></div>
        </div>
        <div className="s-card s-title-card">
          <span className="s-badge"><Leaf /></span>
          <span>
            <span className="s-mono">NEW TITLE</span>
            <strong>{result.title}</strong>
            <span className="s-sub">Better than {result.percentile}% of {session.section} tonight</span>
          </span>
        </div>
        {result.revisit && (
          <div className="s-card s-revisit">
            <h2>Kal Relay poochega</h2>
            <div>{result.revisit.question} {result.revisit.why}</div>
          </div>
        )}
        <Link className="s-cta green s-bottom" to={`/parent/${result.guardian.id}`}>{result.guardian.relation} ko report chali gayi ✓</Link>
      </main>
    </div>
  )
}
