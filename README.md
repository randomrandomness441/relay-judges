# Relay

**What's taught in class, carried home.**

Relay is a voice-first homework loop that keeps everyone accountable for a first-generation learner's learning, every day. Built for the Scaler × Wispr Flow *India Runs on Voice* hackathon (Round 2, Inclusive education).

1. **The teacher** says what she taught. Relay maps it to NCERT sections, pages and activities, and flags a skipped section.
2. **The parent**, who may not read, hears about the homework as a voice note.
3. **The child** talks about the lesson in her own language (the *Understanding Call*), then answers the homework and an adaptive practice run in English, by voice.
4. **The teacher** gets a class report next morning: who finished, who understood what, and what to re-teach.

## Run it

```bash
docker compose up
```

Open **http://localhost:3000** in Chrome. No API keys, no `.env` file, no other setup. (After pulling new code, use `docker compose up --build`.)

Without Docker (Python 3.12, Node 22):

```bash
python3 -m venv .venv && .venv/bin/pip install -r backend/requirements-dev.txt
(cd frontend && npm ci && npm run build)
(cd backend && ../.venv/bin/uvicorn relay.main:app --port 3000)
```

## Demo path (about 4 minutes)

Click **▶ Guided demo**. Three live phones (teacher, student, parent) share one sandbox. On each scene press **Play this scene** to see it happen with sample data, then **Next**. To do a step with your own voice, press **Try it yourself** *before* playing the scene.

| Scene | What happens |
|---|---|
| 2:00 PM | Sharma ji logs class 7B by voice; Relay finds 10.2.2 and 10.2.3 and checks continuity |
| Homework | Suggestions only from taught topics; she picks two, adds one by voice, sends |
| 4:00 PM | Riya's parent gets a voice note |
| Phone free | Leg 1, the Understanding Call: **64%** of today's lesson, concept by concept |
| Same sitting | Leg 2, homework in English with a story for the missed idea; Leg 3, Relay Run |
| 9:00 PM | Day-end summary to the parent (sent as soon as the work is done) |
| Next day 8 AM | Class report: 26/30 finished, oxygen is the idea to re-teach |

**Scenarios:** Normal day · Teacher skipped a section · No homework today · Struggling student (Aman) · Parent didn't respond · Untaught question assigned.

**Explore freely** from the home page as Sharma ji (Science), Verma ji (Maths, log only), any of 60 students, or any parent. The **demo controls** tab on the right edge sets the clock (2 PM, 4 PM, 8 PM, 9 PM, next day 8 AM), picks a scenario, and resets.

## Voice, with fallbacks

Every voice step works three ways:

- **Speak.** Browser Web Speech API: `hi-IN` for Hindi and Hinglish turns, `en-IN` for English turns. Needs Chrome and microphone permission; Chrome's recogniser also needs internet.
- **Use sample answer.** Scripted lines for three personas: Riya (average), Aman (struggling), Pooja (strong).
- **Type.** A small text box.

Relay speaks with the browser's `speechSynthesis`. Hindi voice quality depends on the voices installed on the device.

## Keyless mode and AI mode

| | Keyless (default) | AI mode (keys set) |
|---|---|---|
| Teacher log | Rules: section, pages, activities, examples | Claude, using `docs/teacher_agent_prompt.md` |
| Answer judging | Transparent keyword rubric per concept | Claude judges meaning; the same scoring table applies |
| Stories | Authored Hinglish stories | Claude retells them around the child's answer |
| Voice out | Browser voice | Sarvam voice, if its key is set |

Any API error, timeout or unusable reply falls back to the keyless path, so a session never gets stuck. The guided demo's scripted actions always use the keyless path, so it stays fast and repeatable. Sarvam is used for text-to-speech only; speech recognition is always the browser's. The parent call's own AI use is described under "Relay voice app".

To turn AI mode on: `cp .env.example .env`, put real keys in, and run `docker compose up`. If you host a public link with keys set, visitors spend your API credit; the app has no rate limiting.

| Variable | Needed | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | optional | Turns on AI mode |
| `RELAY_CLAUDE_MODEL` | optional | Claude model, default `claude-opus-5-5` |
| `SARVAM_API_KEY` | optional | Sarvam text-to-speech |
| `RELAY_DATA_DIR` | optional | Where the SQLite files go (non-Docker runs) |

Placeholder values from `.env.example` are treated as unset. Never commit `.env`.

## How understanding is estimated

The call asks for free recall, probes up to three missed ideas (open question → hint → two choices), sets a misconception trap, and offers a stretch question to stronger answers. Each concept keeps its best evidence: explains 1.00, recalls 0.80, with a prompt 0.60, with a hint 0.35, from two choices 0.20. Today's new concepts weigh double. See [`docs/understanding_call.md`](docs/understanding_call.md); both worked examples (Riya 64%, Aman 3%) are unit tests.

This is a transparent rubric, not a validated assessment. Accuracy claims need pilot data.

## How it's built

One container: FastAPI + SQLModel/SQLite serving a React + Vite + TypeScript app.

```
backend/relay/engines/    pure functions: log parser, suggestions, call, homework judge, run ladder, report, parent notes
backend/relay/services/   teacher, student, parent, notifications, class simulation, guided demo
backend/relay/providers/  Claude and Sarvam behind keyless fallbacks
backend/relay/sandbox.py  one SQLite file per browser (cookie relay_sid), removed after 48 h
frontend/src/pages/       teacher, student, parent and demo screens
seed/                     curriculum and question bank
```

Phones stay in sync by polling `GET /api/sync` every second. API docs are at `/api/docs`.

```bash
cd backend && ../.venv/bin/python -m pytest
```

## Prototype limits

- The school, teachers, students and phone numbers are fictional. WhatsApp is simulated; nothing is sent anywhere.
- Classmates nobody plays are filled in by a deterministic simulation, so the morning report has a full class.
- The demo covers one day (Mon 30 Nov 2026). Maths is teaching-log only.
- `seed/sci7_ch10_relay.json` was written for this build: bank entries for concepts the starter bank did not cover, evidence rules, and homework rubrics. Have a teacher review it before real use. One change to the starter bank: the stretch question credits "leaves make the food" (c2), as the worked example in the call spec requires.
- NCERT question stems are paraphrased. Production use needs permission or licensed content.

## Built by voice with Wispr Flow

The hackathon asks teams to direct the build by voice with **Wispr Flow**.

<!-- TEAM: before submitting, replace this comment with how you actually used Wispr Flow (which instructions you dictated, a screenshot or two). -->

## Relay voice app

The voice app opens at `/` and `/relay` (`/relay?reset=1` restores the sample data). The older screens are at `/classic`.

- **Teacher** (`/teach/sharma` science, `/teach/verma` maths): starts empty and shows only what is asked for. Saying what
  was taught saves the note and shows an in-app notification; then the class, weakest children, practice homework
  (sent only on "भेज दो"), or "close the app".
- **Parent** (`/call/riya`): a short opening (homework is ready, 30–40 minutes), then any question. Answers are kind and
  general, from saved facts. Open talk about home is written by Sarvam; the child's name is replaced in those requests.
- **Child** (`/learn/riya`): ten questions, science then maths. A child can stop the teacher at any time to ask. The
  teacher explains with an example, asks if there is another doubt, and returns to the same question. "Explain this"
  uses a written example; other questions are answered live by Sarvam and can be wrong. Mentions of harm get a fixed
  reply pointing to a trusted adult and Childline 1098.

Every spoken sentence goes to one agent, which chooses one action; see [`docs/architecture.md`](docs/architecture.md).
Interrupting while Relay speaks: the mic button, or a stop word such as "रुको", "stop", "बस" or "सर".

**Last week's records and classmates are seeded sample data.** What a child does today is saved and shown to the teacher,
including a flag when the child mentions harm. Notifications and homework stay inside this app.

`?demo=1` adds tap choices, the reason for each slide, "next day" and a labelled sample class.

Limits: browser speech recognition with keyword matching; one fixed lesson per subject that does not yet change with the teacher's
recording; no book fallback; calls do not ring a phone; not yet tried with children.

