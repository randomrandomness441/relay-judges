// The pictures a parent or child sees. Each is described by a small spec from the server.
export interface Idea { label: string; mark: 'own' | 'helped' | 'open' | 'todo' }
export type Level = 'good' | 'ok' | 'low' | 'none'
export type Spec =
  | { kind: 'roti'; n: number; filled: number; label: string; count?: number }
  | { kind: 'ideas'; title: string; items: Idea[] }
  | { kind: 'clock'; minutes: number }
  | { kind: 'report'; title: string; rows: { icon: string; label: string; value: string; level: Level }[] }
  | { kind: 'trend'; title: string; days: { day: string; level: Level }[] }
  | { kind: 'skills'; title: string; good: string[]; practice: string[] }
  | { kind: 'ask'; title: string; q: string; a: string }
  | { kind: 'journey'; title: string; rows: { label: string; days: { day: string; level: Level; topic: string }[] }[] }
  | { kind: 'steps'; title: string; items: { icon: string; label: string }[] }
  | { kind: 'cuts' }
  | { kind: 'two'; a: number; b: number; la: string; lb: string }
  | { kind: 'same' }
  | { kind: 'plant'; on: string[]; mark: string | null }
  | { kind: 'stairs'; done: number; stuck: boolean }
  | { kind: 'week'; days: { day: string; done: boolean }[] }

const INK = '#1D1D1F'
const T = ({ x, y, size = 22, fill = INK, children }: { x: number; y: number; size?: number; fill?: string; children: string }) =>
  <text x={x} y={y} textAnchor="middle" fontSize={size} fontWeight={700} fill={fill}>{children}</text>
const equal = (n: number) => Array<number>(n).fill(1 / n)

function Disc({ cx, cy, r, shares, filled }: { cx: number; cy: number; r: number; shares: number[]; filled: number }) {
  let from = -Math.PI / 2
  const point = (t: number) => `${cx + r * Math.cos(t)} ${cy + r * Math.sin(t)}`
  return (
    <g>
      <circle cx={cx} cy={cy} r={r + 5} fill="#C98B3C" />
      {shares.map((share, i) => {
        const to = from + share * 2 * Math.PI
        const d = `M${cx} ${cy}L${point(from)}A${r} ${r} 0 ${share > 0.5 ? 1 : 0} 1 ${point(to)}Z`
        from = to
        return <path key={i} className="grow" style={{ animationDelay: `${i * 0.12}s` }} d={d}
          fill={i < filled ? '#FF9F0A' : '#F8D9A0'} stroke="#7A4A12" strokeWidth={3} />
      })}
    </g>
  )
}

const MARKS: Record<string, [number, number]> = {
  leaf: [200, 88], sun: [44, 42], water: [72, 196], air: [62, 108], o2: [258, 46], root: [150, 196],
}

function Plant({ on, mark }: { on: string[]; mark: string | null }) {
  const at = mark ? MARKS[mark] : null
  return (
    <>
      <rect width="300" height="220" rx="20" fill="#DDF1FF" />
      <path d="M0 178Q80 168 150 178T300 178V220H0Z" fill="#B98A5A" />
      <path d="M150 178v34M150 190l-28 22M150 194l30 20" stroke="#6B4423" strokeWidth="5" fill="none" strokeLinecap="round" />
      <path d="M150 180V70" stroke="#237A4B" strokeWidth="10" strokeLinecap="round" />
      <path d="M154 100C176 50 236 46 258 76C232 118 184 128 154 100Z" fill="#2FB574" stroke="#176340" strokeWidth="3" />
      <path d="M148 134C120 104 76 110 64 138C90 166 130 162 148 134Z" fill="#279F65" stroke="#176340" strokeWidth="3" />
      {on.includes('sun') && <g className="grow"><circle cx="44" cy="42" r="22" fill="#FFC93C" />
        <path d="M72 56L170 84" stroke="#F5A300" strokeWidth="5" strokeDasharray="7 7" /></g>}
      {on.includes('water') && <g className="grow">{[[60, 194], [84, 206], [104, 190]].map(([x, y]) =>
        <path key={x} d={`M${x} ${y - 12}q10 14 0 19q-10-5 0-19Z`} fill="#0A84FF" />)}</g>}
      {on.includes('air') && <g className="grow"><circle cx="48" cy="108" r="20" fill="#D6DBE3" /><T x={48} y={113} size={13}>CO₂</T>
        <path d="M72 106L170 92" stroke="#6E6E73" strokeWidth="4" strokeDasharray="6 6" /></g>}
      {on.includes('o2') && <g className="grow"><circle cx="262" cy="40" r="20" fill="#fff" /><T x={262} y={45} size={13}>O₂</T>
        <circle cx="234" cy="26" r="9" fill="#fff" /></g>}
      {on.includes('food') && <g className="grow"><rect x="190" y="132" width="62" height="28" rx="14" fill="#fff" />
        <T x={221} y={151} size={13}>खाना</T></g>}
      {at && <g className="grow"><circle cx={at[0]} cy={at[1]} r="30" fill="none" stroke="#FF453A" strokeWidth="5" />
        <T x={at[0]} y={at[1] + 8} size={24} fill="#FF453A">?</T></g>}
    </>
  )
}

const STEPS = ['शुरू', 'आधे रास्ते', 'पास', 'मंज़िल']

function draw(spec: Spec, name: string) {
  switch (spec.kind) {
    case 'roti': {
      const count = spec.count ?? 1
      const r = count > 1 ? 44 : 82
      return <>{Array.from({ length: count }, (_, i) =>
        <Disc key={i} cx={150 + (i - (count - 1) / 2) * 100} cy={100} r={r} shares={equal(spec.n)} filled={spec.filled} />)}
        {spec.label && <T x={150} y={212}>{spec.label}</T>}</>
    }
    case 'clock': {
      const angle = (spec.minutes / 60) * 2 * Math.PI - Math.PI / 2
      return <><circle cx="150" cy="100" r="82" fill="#fff" stroke="#1D1D1F" strokeWidth="6" />
        <path d={`M150 100L150 28A72 72 0 ${spec.minutes > 30 ? 1 : 0} 1 ${150 + 72 * Math.cos(angle)} ${100 + 72 * Math.sin(angle)}Z`} fill="#FFD60A" />
        <T x={150} y={212}>{`${spec.minutes} मिनट`}</T></>
    }
    case 'ideas': case 'report': case 'trend': case 'skills': case 'steps': case 'ask': case 'journey':
      return null
    case 'cuts':
      return <><Disc cx={78} cy={105} r={62} shares={[0.5, 0.5]} filled={0} /><Disc cx={222} cy={105} r={62} shares={[0.72, 0.28]} filled={0} />
        <T x={78} y={206}>A</T><T x={222} y={206}>B</T></>
    case 'two':
      return <><Disc cx={78} cy={100} r={60} shares={equal(spec.a)} filled={1} /><Disc cx={222} cy={100} r={60} shares={equal(spec.b)} filled={1} />
        <T x={78} y={205}>{spec.la}</T><T x={222} y={205}>{spec.lb}</T></>
    case 'same':
      return <><Disc cx={78} cy={100} r={60} shares={equal(2)} filled={1} /><Disc cx={222} cy={100} r={60} shares={equal(4)} filled={2} />
        <T x={78} y={205}>1/2</T><T x={222} y={205}>2/4</T></>
    case 'plant':
      return <Plant on={spec.on} mark={spec.mark} />
    case 'stairs': {
      const at = Math.min(spec.done, 3)
      return <>{STEPS.map((label, i) => <g key={label}>
        <rect className="grow" style={{ animationDelay: `${i * 0.12}s` }} x={12 + i * 72} y={150 - i * 34} width="62" height={40 + i * 34} rx="12"
          fill={i < spec.done ? '#30C463' : i === spec.done ? (spec.stuck ? '#FF9F0A' : '#FFD60A') : '#E5E5EA'} />
        <T x={43 + i * 72} y={208} size={12} fill="#6E6E73">{label}</T></g>)}
        <circle cx={43 + at * 72} cy={126 - at * 34} r="17" fill="#AF52DE" /><T x={43 + at * 72} y={132 - at * 34} size={16} fill="#fff">{name}</T></>
    }
    case 'week':
      return <>{spec.days.map((d, i) => <g key={d.day}>
        <circle className="grow" style={{ animationDelay: `${i * 0.1}s` }} cx={28 + i * 49} cy="100" r="22" fill={d.done ? '#FFC93C' : '#E5E5EA'} />
        {d.done && <T x={28 + i * 49} y={108}>✓</T>}<T x={28 + i * 49} y={150} size={12} fill="#6E6E73">{d.day}</T></g>)}</>
  }
}

const MARK = { own: ['✓', 'खुद समझा'], helped: ['◐', 'मदद से'], open: ['✕', 'बाकी'], todo: ['○', 'आगे'] } as const

/** A progress chart anyone can read: one row per idea, with a colour, a symbol and a word. */
function Ideas({ title, items, focus }: { title: string; items: Idea[]; focus: number | null }) {
  return (
    <div className="h-ideas">
      <b>{title}</b>
      <ul>
        {items.map((i, n) => (
          <li key={n} className={`${i.mark} ${lit(focus, n)}`}>
            <i aria-hidden="true">{MARK[i.mark][0]}</i><span>{i.label}</span><small>{MARK[i.mark][1]}</small>
          </li>
        ))}
      </ul>
    </div>
  )
}

/** While Relay explains one part of a chart, that part stands out. */
const lit = (focus: number | null, n: number) => focus === null ? '' : focus === n ? 'lit' : 'dim'
const FACE: Record<Level, string> = { good: '😊', ok: '🙂', low: '🤔', none: '⏳' }
const WORD: Record<Level, string> = { good: 'अच्छी', ok: 'ठीक', low: 'कम', none: '—' }

function Report({ spec, focus }: { spec: Extract<Spec, { kind: 'report' }>; focus: number | null }) {
  return (
    <div className="h-chart">
      <b>{spec.title}</b>
      {spec.rows.map((r, n) => (
        <div key={r.label} className={`h-row ${r.level} ${lit(focus, n)}`}>
          <i aria-hidden="true">{r.icon}</i><span><small>{r.label}</small>{r.value}</span><em aria-hidden="true">{FACE[r.level]}</em>
        </div>
      ))}
    </div>
  )
}

function Trend({ spec, focus }: { spec: Extract<Spec, { kind: 'trend' }>; focus: number | null }) {
  return (
    <div className="h-chart">
      <b>{spec.title}</b>
      <div className="h-bars">
        {spec.days.map((d, n) => (
          <div key={n} className={`${d.level} ${lit(focus, n)}`}>
            <em aria-hidden="true">{FACE[d.level]}</em><i /><span>{d.day}</span><small>{WORD[d.level]}</small>
          </div>
        ))}
      </div>
    </div>
  )
}

function Skills({ spec, focus }: { spec: Extract<Spec, { kind: 'skills' }>; focus: number | null }) {
  const box = (n: number, cls: string, title: string, list: string[]) => (
    <div className={`h-box ${cls} ${lit(focus, n)}`}>
      <small>{title}</small>
      {list.length ? <ul>{list.map((x) => <li key={x}>{x}</li>)}</ul> : <p>अभी जानकारी नहीं</p>}
    </div>
  )
  return <div className="h-chart"><b>{spec.title}</b>{box(0, 'good', '✓ आता है', spec.good)}{box(1, 'ok', '✎ सीखना है', spec.practice)}</div>
}

function Steps({ spec, focus }: { spec: Extract<Spec, { kind: 'steps' }>; focus: number | null }) {
  return (
    <div className="h-chart">
      <b>{spec.title}</b>
      <div className="h-steps">
        {spec.items.map((x, n) => <div key={x.label} className={lit(focus, n)}><i aria-hidden="true">{x.icon}</i><span>{n + 1}. {x.label}</span></div>)}
      </div>
    </div>
  )
}

export default function Picture({ spec, name = '', focus = null }: { spec: Spec; name?: string; focus?: number | null }) {
  if (spec.kind === 'ideas') return <Ideas title={spec.title} items={spec.items} focus={focus} />
  if (spec.kind === 'report') return <Report spec={spec} focus={focus} />
  if (spec.kind === 'trend') return <Trend spec={spec} focus={focus} />
  if (spec.kind === 'skills') return <Skills spec={spec} focus={focus} />
  if (spec.kind === 'steps') return <Steps spec={spec} focus={focus} />
  if (spec.kind === 'journey') return (
    <div className="h-chart">
      <b>{spec.title}</b>
      {spec.rows.map((r, n) => (
        <div key={r.label} className={`h-journey ${lit(focus, n)}`}>
          <small>{r.label}</small>
          <ol>{r.days.map((d, i) => <li key={i} className={d.level} title={d.topic}>
            <i aria-label={WORD[d.level]}>{d.level === 'none' ? '' : FACE[d.level]}</i><span>{d.day}</span></li>)}</ol>
          <p>आज: {r.days[r.days.length - 1].topic}</p>
        </div>
      ))}
    </div>
  )
  if (spec.kind === 'ask') return (
    <div className="h-chart">
      <b>{spec.title}</b>
      <div className={`h-box ok ${lit(focus, 0)}`}><small>❓ पूछिए</small><p className="h-qa">{spec.q}</p></div>
      <div className={`h-box good ${lit(focus, 0)}`}><small>✓ सही जवाब</small><p className="h-qa">{spec.a}</p></div>
    </div>
  )
  return <svg viewBox="0 0 300 220" role="img" aria-label="Lesson picture">{draw(spec, name.slice(0, 1))}</svg>
}
