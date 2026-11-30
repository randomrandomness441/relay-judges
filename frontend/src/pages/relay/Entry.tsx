// The first screen: who is holding the phone? Tap a picture, or say it.
import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { post } from '../../lib/api'
import { Halo, Phone, Round, useTalk } from './shared'

const WHO: [string, string, string, string[]][] = [
  ['/call/riya', '👪', 'मम्मी-पापा', ['मम्मी', 'मम्मा', 'पापा', 'माँ', 'मां', 'पिता', 'माता', 'अभिभावक', 'parent', 'mummy', 'papa']],
  ['/learn/riya', '🎒', 'बच्चा', ['बच्चा', 'बच्ची', 'स्टूडेंट', 'विद्यार्थी', 'पढ़ना', 'पढ़ाई', 'child', 'student']],
  ['/teach/sharma', '🧑‍🏫', 'टीचर', ['टीचर', 'शिक्षक', 'अध्यापक', 'मास्टर', 'सर', 'मैडम', 'teacher']],
]
const PROMPT = 'आप कौन हैं? बोलिए: मम्मी-पापा, बच्चा, या टीचर।'

export default function Entry() {
  const navigate = useNavigate()
  const [sorry, setSorry] = useState('')
  const [params] = useSearchParams()
  const [note, setNote] = useState('')
  // /relay?reset=1 starts the sample data again, before a new recording.
  useEffect(() => {
    if (params.get('reset') !== '1') return
    post('/demo/reset', {}).then(() => {
      setNote('नया डेटा तैयार ✓')
      navigate('/relay', { replace: true })
    }).catch(() => setNote('रीसेट नहीं हुआ, पेज दोबारा खोलिए'))
  }, [params, navigate])
  const talk = useTalk((said) => {
    const words = ` ${said.toLowerCase().replace(/[.,!?।-]/g, ' ')} `
    const hit = WHO.find(([, , , keys]) => keys.some((k) => words.includes(` ${k} `)))
    if (hit) { talk.halt(); return navigate(hit[0]) }
    setSorry(`“${said}” — ${PROMPT}`)
    talk.say(PROMPT)
  })
  return (
    <Phone mood={talk.mood} title="">
      <div className="h-body">
        <Halo />
        <h1>रिले</h1>
        {WHO.map(([to, face, label]) => (
          <button className="h-big h-role" key={to} onClick={() => { talk.halt(); navigate(to) }}>
            <span aria-hidden="true">{face}</span>{label}
          </button>
        ))}
      </div>
      <div className="h-heard" role="status">
        {talk.heard || note || (talk.mood === 'listening' ? 'सुन रहा हूँ…' : sorry || (talk.broken ? 'ऊपर किसी एक को छूइए' : 'या नीला बटन दबाकर बोलिए'))}
      </div>
      <div className="h-bar"><Round color="blue" icon="mic" label="Say who you are" onClick={() => talk.say(PROMPT)} /></div>
    </Phone>
  )
}
