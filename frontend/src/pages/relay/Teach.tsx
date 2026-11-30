// The teacher's screen. It starts empty: the teacher asks, and only what was asked for appears.
import { useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Loading } from '../../components/States'
import { post } from '../../lib/api'
import { DEMO } from '../../lib/demoFlag'
import { useData } from '../../lib/live'
import { Closable, CloseButton, Halo, HomeButton, Phone, Round, useTalk } from './shared'
import { TeacherMenu } from './Menu'
import { Answer, type View } from './Week'

interface Reply { action: 'show' | 'stop' | 'close'; say: string; view: View | null; context: Record<string, unknown> }
const EXAMPLES = ['मेरी कक्षा कैसी चल रही है?', 'कौन से बच्चे कमज़ोर हैं?', 'इनके लिए होमवर्क तैयार करो', 'आज मैंने फोटोसिंथेसिस पढ़ाया']

export default function Teach() {
  const { id = '' } = useParams()
  return <Closable>{(close) => <Assistant key={id} id={id} close={close} />}</Closable>
}

function Assistant({ id, close }: { id: string; close: () => void }) {
  const { data, error } = useData<{ name: string }>(`/teacher-voice/${id}`)
  const [reply, setReply] = useState<Reply | null>(null)
  const [thinking, setThinking] = useState('')
  const [problem, setProblem] = useState('')
  const [typed, setTyped] = useState('')
  const context = useRef<Record<string, unknown>>({})
  const asked = useRef(0)
  const last = useRef('')

  const ask = async (question: string, extra: Record<string, unknown> = {}) => {
    talk.halt()
    const mine = ++asked.current
    setThinking(question)
    setProblem('')
    const got = await post<Reply>(`/agent/teacher/${id}`, { said: question, last: last.current,
      context: { ...context.current, pick: false, ...extra } }).catch(() => null)
    if (mine !== asked.current) return
    setThinking('')
    if (!got) {
      setProblem('जवाब नहीं आ पाया। दोबारा पूछिए।')
      return talk.say('जवाब नहीं आ पाया। दोबारा पूछिए।')
    }
    if (got.action === 'close') return talk.say(got.say, close)
    if (got.action === 'stop') return talk.listen() // quiet, what is on screen stays
    context.current = got.context
    last.current = got.say
    setReply(got)
    talk.say(got.say)
  }
  const talk = useTalk((said) => { ask(said) }, 2200) // a teacher pauses inside a long sentence
  /** Leaving: a reply still on its way is ignored. */
  const drop = () => { asked.current += 1; setThinking(''); talk.halt() }
  if (!data) return <Loading error={error} />
  const view = reply?.view ?? null

  return (
    <Phone mood={talk.mood} title={data.name} right={<TeacherMenu teacher={id} onOpen={drop} />}>
          {/* A new key opens each view at its top. */}
          <div className="h-body" key={reply ? reply.say : 'home'}>
            {view ? <Answer view={view} onChild={(child) => ask('बच्चे की रिपोर्ट', { child, pick: true })} onAsk={ask} /> : (
              <>
                <Halo />
                {!reply && <h1>नमस्ते {data.name}</h1>}
                <p className="h-line" aria-live="polite">{thinking ? `“${thinking}”` : reply?.say ?? 'बोलिए, क्या देखना है?'}</p>
              </>
            )}
          </div>
          {view && <p className="h-caption" aria-live="polite">{thinking ? `“${thinking}”` : reply?.say}</p>}
          <div className="h-heard" role="status">
            {talk.heard || (thinking ? 'सोच रहा हूँ…' : problem || (talk.mood === 'listening' ? 'सुन रहा हूँ…' : talk.broken ? 'माइक नहीं मिला, लिखिए' : 'नीला बटन दबाकर बोलिए'))}
          </div>
          {DEMO && !view && <div className="h-chips">{EXAMPLES.map((x) => <button key={x} onClick={() => ask(x)}>{x}</button>)}</div>}
          {(DEMO || talk.broken) && (
            <form className="h-type" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) ask(typed.trim()); setTyped('') }}>
              <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="पूछिए" aria-label="Type a question" />
            </form>
          )}
          <div className="h-bar">
            <Round color="blue" icon={talk.mood === 'listening' ? 'stop' : 'mic'} label={talk.mood === 'listening' ? 'Done speaking' : 'Ask'}
              onClick={() => talk.mood === 'listening' ? talk.finish() : talk.listen()} />
            <HomeButton onClick={drop} />
            <CloseButton onClick={() => { drop(); close() }} />
          </div>
    </Phone>
  )
}
