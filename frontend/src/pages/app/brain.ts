// What the voice app does with what it hears. Keyword rules, no AI: it only says saved facts.
import type { Picture } from '../../lib/types'

export interface Fact { concept_id: string; text: string; scene: Picture }
export interface Report {
  name: string; ready: boolean; state: 'not_started' | 'leg1' | 'leg2' | 'leg3' | 'done'; streak: number; done_days: number
  week: { day: string; done: boolean; today: boolean }[]; taught: Fact[]; good: Fact[]; trouble: Fact[]
}
export type Place = 'home' | 'today' | 'week' | 'bye'
export type Pending = 'consent' | 'seeReport' | 'goHome' | 'close' | null
export interface View { place: Place; pending: Pending; say: string; fact: Fact | null; missed: number }
export type Outcome = View | 'learn'

const WORDS = {
  learn: ['पढ़ाई शुरू', 'पाठ शुरू', 'पढ़ेगी', 'पढ़ेगा', 'पढ़ना', 'पढ़ूँ', 'पढ़ूं', 'padhegi', 'padhega', 'padhna', 'padhai shuru', 'start lesson', 'lesson'],
  close: ['बंद', 'अलविदा', 'band karo', 'band kar', 'close', 'bye'],
  back: ['वापस', 'पीछे', 'शुरू वाले', 'होम', 'wapas', 'peeche', 'home', 'back'],
  repeat: ['फिर से', 'दोबारा', 'दुबारा', 'phir se', 'dobara', 'repeat', 'again'],
  week: ['हफ्ते', 'हफ़्ते', 'हफ्ता', 'हफ़्ता', 'सप्ताह', 'hafte', 'hafta', 'week'],
  trouble: ['दिक्कत', 'दिक़्क़त', 'मुश्किल', 'कमज़ोर', 'कमजोर', 'गलती', 'dikkat', 'mushkil', 'kamzor', 'galti', 'problem'],
  taught: ['पढ़ाया', 'सिखाया', 'क्या पढ़ा', 'padhaya', 'sikhaya', 'kya padha', 'taught'],
  help: ['मदद', 'क्या करूँ', 'क्या करूं', 'madad', 'kya karu', 'help'],
  today: ['आज', 'कैसा', 'कैसी', 'कैसे', 'रिपोर्ट', 'हाल', 'aaj', 'kaisa', 'kaisi', 'report', 'today'],
  no: ['नहीं', 'नही', 'ना', 'मत', 'nahi', 'nahin', 'no', 'na', 'mat'],
  yes: ['हाँ', 'हां', 'हा', 'जी', 'ठीक', 'अच्छा', 'बिल्कुल', 'haan', 'han', 'ha', 'ji', 'yes', 'ok', 'okay', 'theek', 'thik', 'accha', 'acha', 'bilkul'],
} as const
export type Intent = keyof typeof WORDS | 'unknown'

/** Whole-word match, so "ना" doesn't fire inside "पढ़ना". Order above is the priority. */
export function intent(said: string): Intent {
  const clean = ` ${said.toLowerCase().normalize('NFC').replace(/[.,!?।'"]/g, ' ').replace(/\s+/g, ' ').trim()} `
  for (const [name, words] of Object.entries(WORDS)) {
    if (words.some((w) => clean.includes(` ${w.normalize('NFC')} `))) return name as Intent
  }
  return 'unknown'
}

const view = (place: Place, say: string, pending: Pending = null, fact: Fact | null = null): View =>
  ({ place, say, pending, fact, missed: 0 })

export const consent = (r: Report) => view('home',
  `नमस्ते! यह ${r.name} की पढ़ाई का साथी है। यह माइक से आपकी बात सुनता है और ${r.name} की पढ़ाई की जानकारी रखता है। क्या आप सहमत हैं? हाँ या ना बोलिए।`, 'consent')

export function home(r: Report, greet = true): View {
  const hello = greet ? 'नमस्ते! ' : ''
  if (!r.ready) return view('home', `${hello}आज का पाठ अभी तैयार नहीं है। हफ्ते की रिपोर्ट के लिए "हफ्ता" बोलिए।`)
  if (r.state === 'done') return view('home', `${hello}${r.name} का आज का पाठ पूरा हो गया। क्या आप देखना चाहेंगे?`, 'seeReport')
  const left = r.state === 'not_started' ? 'अभी बाकी है' : 'बीच में रुका है'
  return view('home', `${hello}${r.name} का आज का पाठ ${left}। पढ़ाई के लिए "पढ़ाई शुरू" बोलिए, या पूछिए "आज क्या पढ़ाया"।`)
}

function today(r: Report): View {
  if (r.state !== 'done') {
    return view('today', r.state === 'not_started' ? `${r.name} ने आज का पाठ अभी शुरू नहीं किया है। क्या शुरू वाले पेज पर जाएँ?`
      : `${r.name} का पाठ अभी पूरा नहीं हुआ है। क्या शुरू वाले पेज पर जाएँ?`, 'goHome', r.taught[0] ?? null)
  }
  const good = r.good[0]
  const line = good ? `${r.name} को समझ आया कि ${good.text}।` : `${r.name} ने आज पूरी कोशिश की।`
  return view('today', `${line} आप पूछ सकते हैं, कहाँ दिक्कत हुई।`, null, good ?? r.taught[0] ?? null)
}

const week = (r: Report): View => view('week',
  `इस हफ्ते ${r.name} ने ${r.week.length} में से ${r.done_days} दिन पढ़ाई की। ${r.streak > 1 ? `लगातार ${r.streak} दिन हो गए। शाबाशी दीजिए। ` : ''}क्या शुरू वाले पेज पर जाएँ?`, 'goHome')

export function respond(now: View, said: string, r: Report): Outcome {
  const meant = intent(said)
  if (now.pending === 'consent') {
    if (meant === 'yes') return home(r, false)
    if (meant === 'no') return view('bye', 'ठीक है। हम कुछ नहीं रखेंगे। नमस्ते!')
    return { ...now, say: 'आगे बढ़ने के लिए "हाँ" बोलिए, या रोकने के लिए "ना"।', missed: now.missed + 1 }
  }
  if (now.pending === 'close') {
    if (meant === 'yes' || meant === 'close') return view('bye', 'ठीक है। नमस्ते!')
    if (meant === 'no') return home(r, false)
  }
  if (meant === 'learn') return r.ready ? 'learn' : view('home', 'आज का पाठ अभी तैयार नहीं है।')
  if (meant === 'close') return view(now.place, 'क्या बंद कर दें?', 'close', now.fact)
  if (meant === 'back') return home(r, false)
  if (meant === 'repeat') return { ...now, missed: 0 }
  if (meant === 'week') return week(r)
  if (meant === 'trouble') {
    const hard = r.trouble[0]
    return view('today', r.state !== 'done' ? 'पाठ पूरा होने के बाद बता पाएँगे। क्या शुरू वाले पेज पर जाएँ?'
      : hard ? `थोड़ी दिक्कत यहाँ हुई: ${hard.text}। इसे कल फिर पूछेंगे। क्या शुरू वाले पेज पर जाएँ?`
        : 'आज कोई बड़ी दिक्कत नहीं दिखी। क्या शुरू वाले पेज पर जाएँ?', 'goHome', hard ?? null)
  }
  if (meant === 'taught') {
    const t = r.taught
    return view('today', t.length ? `आज यह पढ़ाया गया: ${t.slice(0, 2).map((f) => f.text).join('। और ')}। क्या शुरू वाले पेज पर जाएँ?`
      : 'आज की जानकारी अभी नहीं आई है। क्या शुरू वाले पेज पर जाएँ?', 'goHome', t[0] ?? null)
  }
  if (meant === 'help') {
    const topic = r.trouble[0] ?? r.good[0] ?? r.taught[0]
    return view('today', topic ? `${r.name} से कहिए कि आपको समझाए: ${topic.text}। सुनकर शाबाशी दीजिए। क्या शुरू वाले पेज पर जाएँ?`
      : `${r.name} से पूछिए कि आज क्या सीखा। क्या शुरू वाले पेज पर जाएँ?`, 'goHome', topic ?? null)
  }
  if (meant === 'today') return today(r)
  if (meant === 'yes') {
    if (now.pending === 'seeReport') return today(r)
    if (now.pending === 'goHome') return view('home', 'और कुछ पूछना है? नहीं तो "बंद करो" बोलिए।')
    return view(now.place, 'क्या शुरू वाले पेज पर जाएँ?', 'goHome', now.fact)
  }
  if (meant === 'no') {
    if (now.pending === 'goHome') return view(now.place, 'ठीक है, और पूछिए।', null, now.fact)
    return view(now.place, 'ठीक है। क्या बंद कर दें?', 'close', now.fact)
  }
  return {
    ...now, missed: now.missed + 1,
    say: 'माफ़ कीजिए, समझ नहीं आया। आप बोल सकते हैं: "आज कैसा रहा", "कहाँ दिक्कत हुई", या "हफ्ता"।',
  }
}
