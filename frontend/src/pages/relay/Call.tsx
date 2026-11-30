// The parent's call, inside the app. Relay says why it is calling, then answers questions.
// What it says comes from saved lesson data; it matches a few everyday words, no AI.
import { useRef, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Loading } from '../../components/States'
import { DEMO } from '../../lib/demoFlag'
import { post } from '../../lib/api'
import { useData } from '../../lib/live'
import Picture, { type Spec } from './Picture'
import { Closable, CloseButton, Halo, HomeButton, Phone, Round, useTalk } from './shared'

interface Beat { say: string; focus: number | null }
interface Answer { action: 'show' | 'stop' | 'close'; say: string; answer: string; beats: Beat[]; pic: Spec | null; source?: string; by: string }
interface CallData { name: string; answers: Record<'hello', { say: string }> }

const ASKS = ['रिया पढ़ाई में कैसी है?', 'कमज़ोर विषय कौन सा है?', 'हम कैसे साथ दें?', 'बस, धन्यवाद']

export default function Call() {
  const { id = '' } = useParams()
  return <Closable>{(close) => <Load id={id} close={close} />}</Closable>
}

function Load({ id, close }: { id: string; close: () => void }) {
  const { data, error } = useData<CallData>(`/call-parent/${id}`)
  if (!data) return <Loading error={error} />
  return <Talk key={id} id={id} data={data} close={close} />
}

function Talk({ id, data, close }: { id: string; data: CallData; close: () => void }) {
  const [screen, setScreen] = useState<'ring' | 'hello' | 'answer' | 'bye'>('ring')
  const [sorry, setSorry] = useState('')
  const [reply, setReply] = useState<Answer | null>(null)
  const [beat, setBeat] = useState<Beat | null>(null) // the sentence being spoken, and the chart part it is about
  const [thinking, setThinking] = useState('')
  const history = useRef<{ q: string; a: string }[]>([])
  const last = useRef(data.answers.hello.say)
  const asked = useRef(0)

  /** Speak one sentence at a time, lighting the part of the chart it talks about, then listen. */
  const explain = ([first, ...rest]: Beat[]) => {
    setBeat(first)
    talk.say(first.say, rest.length ? () => explain(rest) : 'listen')
  }
  const start = () => { setScreen('hello'); talk.say(data.answers.hello.say) }
  const think = async (question: string) => {
    talk.halt()
    const mine = ++asked.current
    setSorry('')
    setThinking(question)
    const got = await post<Answer>(
      `/agent/parent/${id}`, { said: question, last: last.current, history: history.current.slice(-3) }).catch(() => null)
    if (mine !== asked.current) return
    setThinking('')
    if (!got) {
      const again = 'माफ़ कीजिए जी, आवाज़ ठीक से नहीं आई। ज़रा दोबारा पूछिए।'
      setSorry(again)
      return talk.say(again)
    }
    if (got.action === 'stop') return talk.listen()
    if (got.action === 'close') {
      setReply(null)
      setBeat({ say: got.say, focus: null })
      setScreen('bye')
      return talk.say(got.say, close)
    }
    history.current.push({ q: question, a: got.answer })
    last.current = got.say
    setReply(got)
    setScreen('answer')
    talk.ready(got.beats.map((b) => b.say))
    explain(got.beats)
  }
  const talk = useTalk((said) => { think(said) }, 1600)

  /** Leaving: a reply still on its way is ignored. */
  const drop = () => { asked.current += 1; talk.halt() }

  if (screen === 'ring') {
    return (
      <Phone mood="idle" title="रिले">
        <div className="h-body">
          <span className="h-who">{data.name} की पढ़ाई</span><h1>रिले</h1><Halo /><p className="h-line">आपके लिए कॉल</p>
        </div>
        <div className="h-bar">
          <HomeButton />
          <CloseButton onClick={close} />
          <Round color="green" icon="phone" label="Answer" onClick={start} />
        </div>
      </Phone>
    )
  }
  const pic = screen === 'answer' ? reply?.pic : null
  const spoken = screen === 'answer' ? reply?.say ?? '' : screen === 'hello' ? data.answers.hello.say : ''
  return (
    <Phone mood={talk.mood} title="रिले · कॉल">
      <div className="h-body h-orbit">
        {pic ? <div className="h-card" key={reply?.say}><Picture spec={pic} name={data.name} focus={beat?.focus ?? null} /></div> : <Halo />}
        <p className="h-line" aria-live="polite">{thinking ? `“${thinking}”` : beat?.say ?? spoken}</p>
      </div>
      <div className="h-heard" role="status">
        {talk.heard || (thinking ? 'सोच रहा हूँ…' : sorry || (screen === 'bye' ? '' : talk.mood === 'listening' ? 'सुन रहा हूँ…' : 'बोलने के लिए नीला बटन दबाइए'))}
        {DEMO && screen === 'answer' && <small> · {reply?.source === 'ai' ? 'Sarvam wrote this' : `from saved facts${reply?.by === 'ai' ? ', Sarvam understood' : ''}`}</small>}
      </div>
      {(DEMO || talk.broken) && screen !== 'bye' && (
        <>
          <div className="h-chips">{ASKS.map((q) => <button key={q} onClick={() => think(q)}>{q}</button>)}</div>
          <TypeQuestion onAsk={think} />
        </>
      )}
      <div className="h-bar">
        {screen !== 'bye' && <Round color="blue" icon={talk.mood === 'listening' ? 'stop' : 'mic'} label={talk.mood === 'listening' ? 'Done speaking' : 'Ask'}
          onClick={() => talk.mood === 'listening' ? talk.finish() : talk.listen()} />}
        <HomeButton onClick={drop} /><CloseButton onClick={() => { drop(); close() }} />
      </div>
    </Phone>
  )
}

/** For a demo without a mic: type the question instead of saying it. */
function TypeQuestion({ onAsk }: { onAsk: (q: string) => void }) {
  const [typed, setTyped] = useState('')
  return (
    <form className="h-type" onSubmit={(e) => { e.preventDefault(); if (typed.trim()) onAsk(typed.trim()); setTyped('') }}>
      <input value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="कुछ भी पूछिए" aria-label="Type a question" />
    </form>
  )
}
