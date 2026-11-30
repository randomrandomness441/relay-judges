// The one view the teacher asked for: the class, children who need help, one child, a topic list or a homework draft.

type Flag = 'help' | 'watch' | 'good'
interface Standing { done: number; of: number; average: number | null; change: number; flag: Flag; reason: string }
interface ClassData {
  total: number; completion: number; average: number | null; change: number; counts: Record<Flag, number>
  days: { day: string; topic: string; done: number; total: number; average: number | null }[]
  concepts: { text: string; secure: number; weak: number }[]
  students: (Standing & { id: string; name: string; roll: number })[]
}
interface ChildData extends Standing {
  name: string; roll: number; class_average: number | null; action: string
  days: { day: string; topic: string; score: number | null; class_average: number | null }[]
  ideas: { text: string; level: number }[]
}
const FLAG = { help: '🔴 मदद चाहिए', watch: '🟡 नज़र रखें', good: '🟢 ठीक' }
const LEVEL = ['अभी नहीं', 'शुरुआत', 'आधा', 'पक्का', 'पूरा पक्का']
const moved = (n: number) => n > 0 ? `▲ ${n}` : n < 0 ? `▼ ${-n}` : '—'
const Sample = () => <div className="h-tag">नमूना डेटा (sample), 24–28 नवंबर</div>

const Bars = ({ days }: { days: { day: string; value: number | null; note: string }[] }) => (
  <div className="h-days">{days.map((d) => (
    <div key={d.day}><small>{d.value === null ? '✕' : `${d.value}%`}</small><i style={{ height: `${(d.value ?? 0) * 0.65}%` }} /><span>{d.day}</span><small>{d.note}</small></div>
  ))}</div>
)

interface Tagged { id: string; name: string; tags: { subject: string; average: number | null; reason: string }[] }
interface Group { idea: string; q: string; a: string; second: string; names: string[] }
interface Today {
  total: number; finished: number; sample: boolean
  ideas: { idea: string; stuck: number; fixed: number; tip: string }[]
  children: { id: string; name: string; mark: 'help' | 'doing' | 'good' }[]
}
export type View = { section: string } & (
  | { type: 'class'; subject: string; data: ClassData }
  | { type: 'weak'; subject: string; children: Tagged[] }
  | { type: 'child'; subject: string; data: ChildData }
  | { type: 'reteach'; subject: string; concepts: ClassData['concepts'] }
  | { type: 'today'; subject: string; data: Today }
  | { type: 'homework'; subject: string; groups: Group[] }
  | { type: 'sent'; subject: string; count: number }
  | { type: 'record'; heard?: string }
  | { type: 'message'; name: string; text: string; sent: boolean }
  | { type: 'messages'; items: { name: string; from: string; text: string; new: boolean }[] }
  | { type: 'saved'; heard: string; lessons: string[]; pages: string | null; notice: string | null })
const CHILD_MARK = { help: '✕ मदद चाहिए', doing: '◐ बीच में', good: '✓ ठीक' }

const Concepts = ({ concepts }: { concepts: ClassData['concepts'] }) => <>{concepts.map((c) => (
  <div key={c.text} className={`h-meter ${c.secure < 45 ? 'poor' : c.secure < 65 ? 'mid' : ''}`}>
    <span>{c.text}<br /><small>{c.weak} बच्चे बहुत कमज़ोर</small></span><strong>{c.secure}%</strong><div><i style={{ width: `${c.secure}%` }} /></div>
  </div>
))}</>

interface Live { id: string; name: string; answered: number; total: number; score: number | null; status: string; hard: string[]; doubts: number; flag: boolean }
const STATUS: Record<string, string> = { completed: 'पूरा किया', in_progress: 'चल रहा है', ended_early: 'बीच में रोका' }

/** Today's saved lessons, from what children actually said in the app. */
const Today = ({ rows, onChild }: { rows: Live[]; onChild?: (id: string) => void }) => rows.length === 0 ? null : (
  <div className="h-stat done"><b>आज का सेव हुआ काम (लाइव)</b>
    {rows.map((r) => (
      <button key={r.id} className="h-live" onClick={() => onChild?.(r.id)}>
        <span>{r.name} · {STATUS[r.status]}</span><strong>{r.score ?? '—'}%</strong>
        <small>{r.answered}/{r.total} सवाल · {r.doubts} डाउट{r.hard.length ? ` · अटकी बात: ${r.hard[0]}` : ''}{r.flag ? ' · ⚠️ अकेले में बात कीजिए' : ''}</small>
      </button>
    ))}
  </div>
)

export function Answer({ view, onChild, onAsk }: { view: View; onChild: (id: string) => void; onAsk: (q: string) => void }) {
  if (view.type === 'class') {
    const d = view.data
    return (
      <div className="h-stats">
        <h2>{view.section} · {view.subject}</h2>
        <Today rows={(d as unknown as { today?: Live[] }).today ?? []} onChild={onChild} />
        <div className="h-tiles">
          <div><strong>{d.completion}%</strong>होमवर्क पूरा</div>
          <div><strong>{d.average}%</strong>औसत समझ</div>
          <div><strong>{moved(d.change)}</strong>अंक बदलाव</div>
        </div>
        <div className="h-stat"><b>रोज़ की औसत समझ · नीचे: कितनों ने किया</b>
          <Bars days={d.days.map((x) => ({ day: x.day, value: x.average, note: `${x.done}/${x.total}` }))} /></div>
        <div className="h-tiles">{(['help', 'watch', 'good'] as const).map((f) => <div key={f}><strong>{d.counts[f]}</strong>{FLAG[f]}</div>)}</div>
        <Sample />
      </div>
    )
  }
  if (view.type === 'weak') return (
    <div className="h-stats">
      <h2>{view.section} · मदद चाहिए: {view.children.length} ({view.subject})</h2>
      <div className="h-list">{view.children.map((c) => (
        <button key={c.id} className={c.tags.length > 1 ? 'help' : 'watch'} onClick={() => onChild(c.id)}>
          <span>{c.name}</span><span>{c.tags.map((t) => t.subject).join(' + ')}</span>
          {c.tags.map((t) => <small key={t.subject}>{t.subject} {t.average ?? '—'}% · {t.reason}</small>)}
        </button>
      ))}</div>
      <button className="h-primary" onClick={() => onAsk('इनके लिए होमवर्क तैयार करो')}>होमवर्क तैयार करो</button>
      <Sample />
    </div>
  )
  if (view.type === 'child') {
    const d = view.data
    return (
      <div className="h-stats">
        <h2>{d.name} · {view.subject}</h2>
        {(d as unknown as { today?: Live | null }).today && <Today rows={[(d as unknown as { today: Live }).today]} />}
        <div className="h-tiles">
          <div><strong>{d.done}/{d.of}</strong>दिन होमवर्क</div>
          <div><strong>{d.average ?? '—'}%</strong>समझ (कक्षा {d.class_average}%)</div>
          <div><strong>{moved(d.change)}</strong>अंक बदलाव</div>
        </div>
        <div className={`h-stat ${d.flag === 'good' ? 'done' : 'nudge'}`}><b>{FLAG[d.flag]} · {d.reason}</b>{d.action}</div>
        <div className="h-stat"><b>दिन-ब-दिन समझ · नीचे: कक्षा का औसत</b>
          <Bars days={d.days.map((x) => ({ day: x.day, value: x.score, note: `${x.class_average}%` }))} /></div>
        <div className="h-stat"><b>हर बात पर पकड़</b>
          {d.ideas.map((i) => (
            <div key={i.text} className={`h-meter ${i.level <= 1 ? 'poor' : i.level === 2 ? 'mid' : ''}`}>
              <span>{i.text}</span><small>{LEVEL[i.level]}</small><div><i style={{ width: `${i.level * 25}%` }} /></div>
            </div>
          ))}</div>
        <Sample />
      </div>
    )
  }
  if (view.type === 'reteach') return (
    <div className="h-stats">
      <h2>{view.section} · {view.subject}: दोबारा पढ़ाइए</h2>
      <div className="h-stat"><b>कितने % बच्चों को पक्की</b><Concepts concepts={view.concepts} /></div>
      <Sample />
    </div>
  )
  if (view.type === 'today') {
    const d = view.data
    return (
      <div className="h-stats">
        <h2>{view.section} · {view.subject}: आज</h2>
        <div className="h-stat"><b>पाठ पूरा किया</b><strong>{d.total} में से {d.finished}</strong></div>
        {d.ideas[0] && <div className="h-stat"><b>सबसे ज़्यादा अटके</b>{d.ideas[0].idea}<br />{d.ideas[0].stuck} अटके, {d.ideas[0].fixed} ने बाद में सही किया</div>}
        {d.ideas[0] && <div className="h-stat"><b>कल के लिए सुझाव</b>{d.ideas[0].tip}</div>}
        <div className="h-stat"><b>आज के बच्चे</b><div className="h-kids">{d.children.map((c) =>
          <button key={c.id} className={c.mark} onClick={() => onChild(c.id)}>{c.name} <small>{CHILD_MARK[c.mark]}</small></button>)}</div></div>
        {d.sample && <div className="h-tag">नमूना डेटा (sample)</div>}
      </div>
    )
  }
  if (view.type === 'homework') return (
    <div className="h-stats">
      <h2>{view.section} · {view.subject}: तैयार होमवर्क</h2>
      {view.groups.map((g) => (
        <div key={g.idea} className="h-stat"><b>{g.names.length} बच्चे · {g.idea}</b>
          1. {g.q} <small>(उत्तर: {g.a})</small><br />2. {g.second}<br /><small>{g.names.join(', ')}</small></div>
      ))}
      <button className="h-primary" onClick={() => onAsk('भेज दो')}>भेज दो</button>
    </div>
  )
  if (view.type === 'record') return (
    <div className="h-stats">
      <h2>{view.section}: आज क्या पढ़ाया?</h2>
      <div className="h-stat nudge"><b>{view.heard ? 'अभी सेव नहीं हुआ' : 'बोलिए'}</b>
        {view.heard ? `सुना: “${view.heard}”` : 'जैसे: “आज मैंने फोटोसिंथेसिस पढ़ाया”'}</div>
    </div>
  )
  if (view.type === 'saved') return (
    <div className="h-stats">
      {view.notice && <div className="h-notice" role="status"><b>🔔 संदेश सेव हुआ</b>{view.notice}<small>(ऐप के अंदर; फ़ोन पर कुछ नहीं गया)</small></div>}
      <div className="h-stat done"><strong>सेव हो गया ✓</strong><br />{view.section} · आज का नोट</div>
      <div className="h-stat"><b>पढ़ाया गया पाठ</b>
        {view.lessons.length ? view.lessons.map((x) => <div key={x}>{x}</div>) : 'आज कक्षा नहीं हुई'}
        {view.pages && <small>पेज {view.pages}</small>}</div>
      <div className="h-stat"><b>आपने कहा</b>“{view.heard}”</div>
    </div>
  )
  if (view.type === 'message') return (
    <div className="h-stats">
      <div className={`h-stat ${view.sent ? 'done' : ''}`}><strong>{view.sent ? 'सेव हो गया ✓' : 'भेजने से पहले देखिए'}</strong><br />{view.name} के माता-पिता</div>
      <div className="h-stat">“{view.text}”</div>
    </div>
  )
  if (view.type === 'messages') return (
    <div className="h-stats">
      {view.items.map((m, i) => <div className="h-stat" key={i}><b>{m.new ? '● ' : ''}{m.name} · {m.from === 'parent' ? 'माता-पिता' : 'बच्चा'}</b>“{m.text}”</div>)}
    </div>
  )
  if (view.type === 'sent') return (
    <div className="h-stats">
      <div className="h-stat done"><strong>भेज दिया ✓</strong><br />{view.count} बच्चों के अगले {view.subject} पाठ में।</div>
    </div>
  )
  return null
}
