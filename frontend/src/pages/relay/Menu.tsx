// One button on the teacher and child screens: everything can also be done by tapping, for when speaking is not possible.
import { useEffect, useState } from 'react'
import { get, post } from '../../lib/api'
import { useRecognizer } from '../../lib/speech'

interface Idea { id?: string; text: string; score: number; mark: 'strong' | 'ok' | 'weak'; practice?: boolean }
interface ChildBoard {
  name: string; overall: number | null
  subjects: { key: string; name: string; chapter: string; score: number | null; ideas: Idea[] }[]
  past: { date: string; day: string; subject: string; topic: string; score: number | null }[]
}
interface ClassBoard {
  section: string
  subjects: { key: string; name: string; chapter: string; score: number | null; topics: (Idea & { weak: number })[]
    students: { id: string; name: string; score: number | null; revise: string | null; ideas: Idea[] }[] }[]
}
interface Note { id: number; date: string; today: boolean; text: string; lessons: string[] }

const MARK = { strong: '✓ पक्का', ok: '◐ बन रहा है', weak: '↻ दोहराना है' }
const pct = (v: number | null) => v === null ? '—' : `${v}%`

const Meter = ({ label, score, mark, note }: { label: string; score: number | null; mark?: string; note?: string }) => (
  <div className={`h-meter ${mark === 'weak' ? 'poor' : mark === 'ok' ? 'mid' : ''}`}>
    <span>{label}{note && <><br /><small>{note}</small></>}</span><strong>{pct(score)}</strong><div><i style={{ width: `${score ?? 0}%` }} /></div>
  </div>
)

function useLoad<T>(path: string, again = 0) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    let live = true
    setError('')
    get<T>(path).then((d) => live && setData(d)).catch(() => live && setError('लोड नहीं हुआ। दोबारा खोलिए।'))
    return () => { live = false }
  }, [path, again])
  return { data, error }
}

const Tabs = <T extends string>({ value, options, onPick }: { value: T; options: [T, string][]; onPick: (v: T) => void }) => (
  <div className="h-tabs">{options.map(([v, label]) => <button key={v} className={v === value ? 'on' : ''} onClick={() => onPick(v)}>{label}</button>)}</div>
)

/** The single menu button, and the sheet it opens. */
function Sheet({ items, onOpen, children }: { items: [string, string][]; onOpen: () => void; children: (page: string, close: () => void) => React.ReactNode }) {
  const [page, setPage] = useState<string | null>(null)
  const close = () => setPage(null)
  return (
    <>
      <button className="h-menu" aria-label="Menu" onClick={() => { onOpen(); setPage('') }}>☰</button>
      {page !== null && (
        <div className="h-sheet" role="dialog" aria-label="Menu">
          <header>
            {page ? <button onClick={() => setPage('')} aria-label="Back">‹</button> : <span />}
            <b>{items.find(([k]) => k === page)?.[1] ?? 'मेन्यू'}</b>
            <button onClick={close} aria-label="Close menu">✕</button>
          </header>
          <div className="h-page">
            {page === '' ? items.map(([k, label]) => <button key={k} className="h-big" onClick={() => setPage(k)}>{label}</button>) : children(page, close)}
          </div>
        </div>
      )}
    </>
  )
}

function Lessons({ teacher }: { teacher: string }) {
  const [section, setSection] = useState<'7B' | '7A'>('7B')
  const [saved, setSaved] = useState(0)
  const [edit, setEdit] = useState<{ id: number | null; text: string } | null>(null)
  const [status, setStatus] = useState('')
  const { data, error } = useLoad<{ notes: Note[] }>(`/board/notes/${teacher}/${section}`, saved)
  const mic = useRecognizer('hi-IN', (said) => setEdit((e) => e && { ...e, text: `${e.text} ${said}`.trim() }), () => {}, 2500)
  const save = async () => {
    if (!edit || edit.text.trim().length < 3) return
    mic.cancel()
    const res = await post<{ saved: boolean; say: string }>(`/board/notes/${teacher}/${section}`, { text: edit.text.trim(), id: edit.id }).catch(() => null)
    setStatus(res?.say ?? 'सेव नहीं हुआ। दोबारा कोशिश कीजिए।')
    if (res?.saved) { setEdit(null); setSaved((n) => n + 1) }
  }
  return (
    <>
      <Tabs value={section} options={[['7B', '7B'], ['7A', '7A']]} onPick={(v) => { setSection(v); setEdit(null); setStatus('') }} />
      {status && <p className="h-status" role="status">{status}</p>}
      {edit ? (
        <div className="h-edit">
          <textarea value={edit.text} rows={5} aria-label="Lesson note" placeholder="आज क्या पढ़ाया? लिखिए या माइक दबाइए" onChange={(e) => setEdit({ ...edit, text: e.target.value })} />
          <button onClick={() => mic.toggle()}>{mic.listening ? '■ रोकिए' : '🎙 बोलकर लिखिए'}</button>
          <button className="primary" onClick={save}>सेव कीजिए</button>
          <button onClick={() => { mic.cancel(); setEdit(null) }}>रद्द</button>
        </div>
      ) : <button className="h-big" onClick={() => { setEdit({ id: null, text: '' }); setStatus('') }}>+ नया पाठ</button>}
      {error && <p>{error}</p>}
      {data?.notes.map((n) => (
        <div className="h-stat" key={n.id}>
          <b>{n.today ? 'आज' : n.date}</b>{n.lessons.join(', ')}
          {n.text && <small>“{n.text}”</small>}
          <button className="h-link" onClick={() => { setEdit({ id: n.id, text: n.text }); setStatus('') }}>बदलिए</button>
        </div>
      ))}
    </>
  )
}

function ClassProgress() {
  const [section, setSection] = useState<'7B' | '7A'>('7B')
  const [subject, setSubject] = useState<'sci' | 'math'>('sci')
  const [view, setView] = useState<'topics' | 'students'>('topics')
  const [open, setOpen] = useState('')
  const { data, error } = useLoad<ClassBoard>(`/board/class/${section}`)
  const sub = data?.section === section ? data.subjects.find((x) => x.key === subject) : undefined
  return (
    <>
      <Tabs value={section} options={[['7B', '7B'], ['7A', '7A']]} onPick={setSection} />
      <Tabs value={subject} options={[['sci', 'विज्ञान'], ['math', 'गणित']]} onPick={setSubject} />
      <Tabs value={view} options={[['topics', 'टॉपिक'], ['students', 'बच्चे']]} onPick={setView} />
      {error && <p>{error}</p>}
      {sub && <div className="h-stat done"><strong>{pct(sub.score)}</strong><br />{sub.chapter}<small>नमूना डेटा + आज का अभ्यास</small></div>}
      {sub && view === 'topics' && sub.topics.map((t) => <Meter key={t.text} label={t.text} score={t.score} mark={t.mark} note={`${t.weak} बच्चों को दोहराना है`} />)}
      {sub && view === 'students' && sub.students.map((c) => (
        <div key={c.id}>
          <button className="h-row" onClick={() => setOpen(open === c.id ? '' : c.id)}>
            <span>{c.name}{c.revise && <small>↻ {c.revise}</small>}</span><strong>{pct(c.score)}</strong>
          </button>
          {open === c.id && c.ideas.map((i) => <Meter key={i.text} label={i.text} score={i.score} mark={i.mark} note={MARK[i.mark]} />)}
        </div>
      ))}
    </>
  )
}

export function TeacherMenu({ teacher, onOpen }: { teacher: string; onOpen: () => void }) {
  return (
    <Sheet items={[['lessons', '📝 पाठ'], ['progress', '📊 प्रगति']]} onOpen={onOpen}>
      {(page) => page === 'lessons' ? <Lessons teacher={teacher} /> : <ClassProgress />}
    </Sheet>
  )
}

function ChildProgress({ id, onPractice }: { id: string; onPractice: (concept: string) => void }) {
  const { data, error } = useLoad<ChildBoard>(`/board/child/${id}`)
  if (!data) return <p>{error || '…'}</p>
  return (
    <>
      <div className="h-stat done"><strong>{pct(data.overall)}</strong><br />कुल प्रगति</div>
      {data.subjects.map((s) => (
        <div key={s.key} className="h-block">
          <h3>{s.name} · {pct(s.score)}</h3><small>{s.chapter}</small>
          {[...s.ideas].sort((a, b) => b.score - a.score).map((i) => (
            <div key={i.text}>
              <Meter label={i.text} score={i.score} mark={i.mark} note={MARK[i.mark]} />
              {i.practice && i.mark !== 'strong' && <button className="h-link" onClick={() => onPractice(i.id!)}>अभ्यास करो</button>}
            </div>
          ))}
        </div>
      ))}
    </>
  )
}

function Past({ id }: { id: string }) {
  const { data, error } = useLoad<ChildBoard>(`/board/child/${id}`)
  if (!data) return <p>{error || '…'}</p>
  return (
    <>{data.past.map((d) => (
      <div className="h-stat" key={d.date + d.subject}>
        <b>{d.day} · {d.subject}</b>{d.topic || 'पाठ'}<small>{d.score === null ? 'होमवर्क नहीं हुआ' : `समझ ${d.score}%`}</small>
      </div>
    ))}</>
  )
}

export function ChildMenu({ id, onOpen, onPractice }: { id: string; onOpen: () => void; onPractice: (concept: string) => void }) {
  return (
    <Sheet items={[['past', '📚 पिछले पाठ'], ['progress', '📊 मेरी प्रगति']]} onOpen={onOpen}>
      {(page, close) => page === 'past' ? <Past id={id} /> : <ChildProgress id={id} onPractice={(c) => { close(); onPractice(c) }} />}
    </Sheet>
  )
}
