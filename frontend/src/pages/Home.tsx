import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import ModeBadge from '../components/ModeBadge'
import { useLive } from '../lib/live'

const HEROES = [['riya', 'Riya', 'average'], ['aman', 'Aman', 'struggling'], ['pooja', 'Pooja', 'strong']] as const

export default function Home() {
  const { meta } = useLive()
  return (
    <div className="home">
      <main>
        <header>
          <ModeBadge />
          <h1>Relay</h1>
          <p className="home-line">What's taught in class, carried home.</p>
          <p>A voice-first homework loop for first-generation learners. The teacher says what she taught, the parent hears a
            voice note, the child talks it through and practises, and the teacher sees the class next morning.</p>
          <div className="home-lane" />
        </header>

        <Link className="home-demo" to="/demo">
          <span>▶ Guided demo</span>
          <small>Recommended · about 4 minutes · no mic or keys needed</small>
        </Link>

        <Link className="home-demo" to="/relay">
          <span>Relay voice app</span>
          <small>Parent call, child lesson and teacher recording</small>
        </Link>

        <h2>Or explore as one person</h2>
        <section className="home-card">
          <h3>Teacher</h3>
          <div className="home-row">
            <Link to="/teacher/sharma">Sharma ji · Science</Link>
            <Link to="/teacher/verma">Verma ji · Maths</Link>
          </div>
        </section>
        <section className="home-card">
          <h3>Student</h3>
          <div className="home-row">
            {HEROES.map(([id, name, kind]) => <Link key={id} to={`/student/${id}`}>{name} <small>{kind}</small></Link>)}
          </div>
          <Picker label="Any student" to={(id) => `/student/${id}`}
            options={(meta?.students ?? []).map((s) => [s.id, `${s.section} · ${s.name}`])} />
        </section>
        <section className="home-card">
          <h3>Parent</h3>
          <div className="home-row">
            {HEROES.map(([id, name]) => <Link key={id} to={`/parent/g_${id}`}>{name}'s parent</Link>)}
          </div>
          <Picker label="Any parent" to={(id) => `/parent/${id}`}
            options={(meta?.students ?? []).map((s) => [s.guardian_id, `${s.guardian} (${s.name}, ${s.section})`])} />
        </section>

        <footer>
          <p><b>Works best in Chrome. Mic optional.</b> Every voice step also has "Use sample answer" and a text box.</p>
          <p>{meta?.school} (fictional) · Your browser has its own private demo copy.</p>
        </footer>
      </main>
    </div>
  )
}

function Picker({ label, options, to }: { label: string; options: string[][]; to: (id: string) => string }) {
  const navigate = useNavigate()
  const [value, setValue] = useState('')
  return (
    <div className="home-pick">
      <select aria-label={label} value={value} onChange={(e) => setValue(e.target.value)}>
        <option value="">{label}…</option>
        {options.map(([id, text]) => <option key={id} value={id}>{text}</option>)}
      </select>
      <button disabled={!value} onClick={() => navigate(to(value))}>Open</button>
    </div>
  )
}

export function TeacherChooser() {
  return (
    <div className="home">
      <main>
        <header><h1>Teacher portal</h1><div className="home-lane" /></header>
        <section className="home-card">
          <h3>Who are you?</h3>
          <div className="home-row">
            <Link to="/teacher/sharma">Mrs Sharma · Science</Link>
            <Link to="/teacher/verma">Mr Verma · Maths (log only)</Link>
          </div>
        </section>
        <footer><Link to="/classic">← Home</Link></footer>
      </main>
    </div>
  )
}
