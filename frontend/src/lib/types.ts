export interface Sync { version: number; clock: string; scenario: string; scene: number }
export interface Meta {
  ai_mode: boolean
  tts: 'browser' | 'sarvam'
  voice_ai: boolean // false when no Sarvam key is set
  live_url: string // the full version, if one is running
  school: string
  teachers: { id: string; name: string; honorific: string; subject_id: string }[]
  students: { id: string; name: string; section: string; guardian_id: string; guardian: string }[]
}
export interface SectionView { id: string; number: string; title: string; short: string; pages: string | null; end_page: number | null }
export interface Task {
  section: string; period: number; start: string; last_stop: SectionView | null
  logged: boolean; no_class?: boolean; draft: boolean; homework: 'assigned' | 'none' | 'log_only' | null
}
export interface TeacherToday {
  teacher: { id: string; honorific: string; subject_id: string }
  date_label: string; tasks: Task[]; left: number
  results: { section: string; done: number; total: number; reteach: boolean; note: string; date: string }[]
  progress: { section: string; total: number; done: number; at: string | null; parts: boolean[] }[]
  chapter: { number: number; title: string }
}
export interface LogCard {
  id: number; status: string; transcript: string; pages: string | null; chapter_number: number
  sections: SectionView[]; gap_sections: SectionView[]
  activities: { number: string; title: string; type: string; what_happens: string }[]
  examples: string[]; continuity: 'continues' | 'revision' | 'gap'; continuity_line: string
}
export interface LogView {
  teacher: { id: string; honorific: string }; section: string; subject: 'science' | 'maths'
  ask: { before: string; bold: string; after: string }; sample: string; card: LogCard | null; locked: boolean
  sections: SectionView[]
}
export interface HomeworkQuestion {
  key: string; question_id: string; number: number; page: number; section_label: string; text: string
  ask_label: string; minutes: number; warning: string | null; selected: boolean
}
export interface HomeworkView {
  log_id: number; section: string; teacher: { honorific: string }; status: 'draft' | 'none' | 'assigned'; log_status: string
  questions: HomeworkQuestion[]; own: { text: string }[]; hidden: number[]; none: boolean; count: number
  minutes: number; families: number; sample_own: string
}
export interface Report {
  ready: boolean; section: string; log_id: number; choice: string | null; arrived: string; set_on: string
  chapter_number: number; reminded: boolean; sections: string[]; total: number; finished: number; average: number
  on_streak: number; bars: { concept_id: string; label: string; understood: number }[]
  misconceptions: { concept_id: string; belief: string; count: number }[]; unfinished: string[]
  suggestion: { kind: 'reteach' | 'move_on'; title: string; body: string; story: string; next_section: string | null } | null
}
export interface ClassPage {
  section: string; subject: string; students: number; done: number; classes: string[]
  chapter: { number: number; title: string; pages: { start: number; end: number | null } }
  map: (SectionView & { status: 'done' | 'next' | 'todo' | 'skipped'; when: string })[]
  recent: { day: string; what: string; tag: string; done: string }[]
  needs_word: { name: string; reason: string; weak: string[] }[]
}
export interface Notice { id: number; kind: string; text: string; link: string | null; created_at: string; played_at: string | null }

export interface StudentToday {
  first_name: string; streak: number; student: { id: string; section_id: string }
  week: { day: string; done: boolean; today: boolean }[]
  science: { mode: 'waiting' | 'full' | 'run_only'; state: string; minutes: number; questions: number; paused: boolean; batons: number | null }
}
export interface Story { concept_id: string | null; text: string; example: string | null }
export interface CallView {
  turns: { prompt: string; answer: string; ack: string; phase: string }[]
  prompt: { phase: string; text: string; choices: string[] | null }
  done: boolean; pct: number; sample: string
  concepts: { id: string; label: string; mark: 'yes' | 'half' | 'no' }[]
}
export interface HomeworkLeg {
  index: number; total: number; bars: (string | null)[]; sample: string
  item: {
    ref: string; source: 'book' | 'teacher'; number: number | null; page: number | null; prompt_en: string
    useful_words: string[]; tries: number; said: string[]; status: 'pending' | 'done'; story: Story | null
    verdict: 'passed' | 'say_english' | 'story' | 'story_partial' | 'moved_on' | null
    model_en: string; idea_ok: boolean; english_ok: boolean
  }
}
export interface RunLeg {
  question: { concept_id: string; kind: string; rung: number; number: number; type: string; q: string; options: string[] | null } | null
  asked: number; max: number; batons: number; label: string | null; sample: string
  last: { correct: boolean; answer: string; story: string | null; say_english: string | null; concept_id: string } | null
  pick: { options: number; top: Pick[] } | null
}
export interface Pick {
  concept_id: string; rung: number; skill: number; difficulty: number; p: number
  fit: number; mistake: number; due: number; seen: number; score: number
}
export interface Picture {
  parts: string[]; mystery?: string[]; focus?: string[]; flows?: string[]; night?: boolean
  zoom?: 'blank' | 'chlorophyll' | 'stomata'
}
export type Purpose = 'ask' | 'correct' | 'fix' | 'hint' | 'say_english' | 'reward'
export interface Frame { purpose: Purpose; scene: Picture; text: string; lang: 'hi-IN' | 'en-IN'; caption: string }
export interface Slide {
  id: string; concept_id: string | null; purpose: Purpose; frames: Frame[]
  listen: { lang: 'hi-IN' | 'en-IN' } | null; choices: string[] | null; hint: Frame | null
  words: string[]; advance: boolean; progress: { done: number; total: number } | null
}
export interface RunResult {
  batons: number; title: string; streak: number; percentile: number
  revisit: { question: string; why: string } | null
  track: { concept_id: string; label: string; kind: string; height: number; misses: number; weak: boolean }[]
  guardian: { id: string; relation: string }
}
export interface Session {
  first_name: string; section: string; mode: string; state: 'not_started' | 'leg1' | 'leg2' | 'leg3' | 'done'
  day_id: number; paused: boolean; call: CallView | null; homework: HomeworkLeg | null; run: RunLeg | null; result: RunResult | null
  slide: Slide | null
}
