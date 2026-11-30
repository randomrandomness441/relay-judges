# Relay architecture

```
Teacher / Parent / Child screen      speech ⇄ text in Chrome, voice from Sarvam
        │  POST /api/agent/{role}/{id}   one endpoint for every sentence
        ▼
agent/brain.py     1. fixed controls: stop, close, "no" (instant, no AI)
                   2. everything else: Sarvam + agent/teacher.md → one action
        ▼
agent/run.py       does that action
        ├─ teacher  save note · class / weak / child / today views · draft and send homework
        ├─ parent   kind answer from saved data · open talk written by Sarvam
        └─ child    mark answer · explain a doubt · return to the question
        ▼
agent/repo.py      saves and counts   →   SQLite
```

- **The AI chooses the action; code does the numbers.** Marks come from the lesson's answer key; scores and charts are
  counted from saved rows.
- **Change behaviour** in `backend/relay/agent/teacher.md`.
- **Safety replies** (harm, illness) are fixed text and flag the child for the teacher.

## What is saved

| Table | When | Holds |
|---|---|---|
| `TeachingLog` | Teacher says what was taught | The note and textbook sections |
| `LessonRun` | Child's lesson, teacher's homework | Where the lesson is |
| `AnswerLog` | After each answer, doubt or worry | Question, words, outcome, tries |
| `ChildSummary` | Recounted after each of those | Answered, score, status, hard ideas, doubts, flag |
| `ConceptMastery` | After each finished practice question | The child's level (0–4) on an idea |
| `Message` | Note, message, absence, meeting or question | From, to, child, kind, words, heard |

Parents save only messages they ask to leave. Score: right first time 1, after help 0.5, not yet 0, over the questions answered.

## Button menus
`services/board.py` serves the ☰ menus from the same tables: progress for a child or class, and lesson notes to add or
edit. They need no AI.

## Level practice
`seed/levels_hi.json` has 20 spoken Hindi questions: five science ideas, four levels each. Homework from a teacher, or a
child asking for practice, runs `engines/ladder.py`: right first time goes up; stuck gets a hint, then two choices, then
the answer and an easier level; right after help stops there; at most four questions. A new child starts from the saved
level, or from the class rating (help 1, watch 2, good 3). The AI judges only answers that key words cannot.

Rules that hold whatever the AI chooses are in [`rules.md`](rules.md).

## Not done
- The child's ten questions are prebuilt (leaf food, half of a half). They do not change with the teacher's note.
- The teacher's note is matched to textbook sections by a topic table, not by the AI.
- Today's real results show as their own card; last week's charts and help flags are still sample data.
- No ranking number. Only help / watch / good from the sample week.
