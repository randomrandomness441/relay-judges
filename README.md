# Relay

**What's taught in class, carried home.**

Relay is a voice-first learning loop for a teacher, a child and a parent. The teacher says what was taught, the child
practises by talking, and the parent hears how things are going in kind, simple Hindi. Built for the Scaler × Wispr
Flow *India Runs on Voice* hackathon (Round 2, Inclusive education).

## Try it

| | |
|---|---|
| **All features** | **Live: https://relay-rkj5.onrender.com/relay** (free hosting: the first visit may take about a minute to wake) |
| **Run the code** | `docker compose up`, then open http://localhost:3000. No key is needed; the app says when a feature needs one |

## Contents

- [Features](#features)
- [Set it up](#set-it-up)
- [Where the API key goes](#where-the-api-key-goes)
- [Use it](#use-it)
- [Put it online](#put-it-online-optional)
- [What Docker Compose does here](#what-docker-compose-does-here)
- [If something goes wrong](#if-something-goes-wrong)
- [How it works](#how-it-works)
- [Data and privacy](#data-and-privacy)
- [Limits](#limits)

## Features

One AI teacher serves all three people. Each person talks; Relay picks one action and does it.

**Not able to speak?** The teacher and child screens have one **☰** button:

| | Menu | Does |
|---|---|---|
| Teacher | 📝 पाठ (Lessons) | See past lessons; add one by typing or dictating; edit one |
| Teacher | 📊 प्रगति (Progress) | Class by topic; each child, topic by topic; both classes and subjects |
| Child | 📚 पिछले पाठ (Past lessons) | Earlier days and how they went |
| Child | 📊 मेरी प्रगति (My progress) | Overall, by chapter, strong ideas and ideas to revise; start practice |

**The measure:** each idea has a level from 0 to 4. Its score is level × 25. A chapter is the average of its ideas, and
overall is the average of chapters. 75 or more is strong; below 50 needs revision. The sample data has one chapter per
subject.

### Teacher
| Say | Relay does |
|---|---|
| "7B class, add this note" | Asks what was taught |
| "आज मैंने फोटोसिंथेसिस पढ़ाया" | Saves the note, shows the textbook sections and an in-app notification |
| "Show me how my class is doing" | Class chart, plus today's saved lessons |
| "Show me the weakest students" | Children who need help, with the subject |
| "How is Riya doing?" | One child's view |
| "Prepare homework", then "भेज दो" | Drafts practice homework and sends it only when told to |
| "रिया की मम्मी को बताइए कि कल कॉपी लानी है", then "भेज दो" | Saves a message the parent can hear |
| "Any messages from parents?" | Reads messages and children's questions |
| "Close the app" | Closes |

Two teachers are set up: Sharma ji (science) and Verma ji (maths).

### Child
- A spoken lesson of ten ready-made questions, science and then maths. Homework sent by the teacher comes first.
- Ask at any time: "I am confused, explain with an example". Relay explains, asks if there is another doubt, and returns
  to the same question.
- "रुको" or "stop" pauses and keeps the place. "बंद करो" ends the lesson and keeps the progress.
- **Level practice:** homework from the teacher, or "मुझे और अभ्यास दो", asks questions that get harder or easier until the
  child's level is found, with a hint, then two choices, when stuck. Five science ideas, four levels each.
- "टीचर से पूछना है…" saves the question for the teacher.
- Each answer and doubt is saved as it happens, so the teacher can see it.
- Words about harm, bullying or hunger get a fixed reply pointing to a trusted adult and Childline 1098, and flag the
  child for the teacher.

### Parent
- A short call: today's homework is ready and takes 30 to 40 minutes.
- Ask "How is my child doing?", "Which subjects need support?" or "How can we help at home?".
- Answers are general and encouraging, with a simple picture. No marks or mistakes.
- "कल वह स्कूल नहीं आएगी" or "टीचर से मिलना है" saves a message for the teacher; "टीचर का कोई संदेश है?" reads theirs.
- "नहीं", "धन्यवाद" or "bye" ends the call.

What Relay will and will not do for each person: [`docs/rules.md`](docs/rules.md).

## Set it up

You need:

- **Google Chrome**, with a microphone (headphones help)
- **Internet**
- **Optional:** a Sarvam AI API key from [dashboard.sarvam.ai](https://dashboard.sarvam.ai), for the full voice AI
- **Either** Docker, **or** Python 3.12 and Node 22

### 1. Get the code

```bash
git clone https://github.com/randomrandomness441/relay-app.git
cd relay-app
```

### 2. Add your API key (optional)

```bash
cp .env.example .env
```

Open `.env` and replace the Sarvam placeholder with your key. See [below](#where-the-api-key-goes).

### 3. Start it (pick one)

**With Docker** (also the choice for Windows); no `.env` file is needed:

```bash
docker compose up
```

**Without Docker** (macOS or Linux):

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
./run-relay.sh
```

`run-relay.sh` prints `SARVAM_API_KEY: set` when it has found your key. The next time, only `./run-relay.sh` is needed;
run the `npm` line again after changing or pulling frontend code.

### 4. Open it

Go to **http://localhost:3000/relay?reset=1** in Chrome and allow the microphone.

Press `Ctrl+C` in the terminal to stop.

## Where the API key goes

In a file named **`.env`** in the top folder of the project, next to `docker-compose.yml`:

```
SARVAM_API_KEY=paste-your-key-here
```

- Leave the other lines as they are. The voice app does not need an Anthropic key.
- Restart the app after changing `.env`.
- Git ignores `.env`. Never commit it, paste it into code or send it in a chat.
- Each person uses their own key. Usage is billed to that key's account.

| Variable | Needed | Purpose |
|---|---|---|
| `SARVAM_API_KEY` | for the full voice AI | Understands what people say, answers open questions, speaks |
| `ANTHROPIC_API_KEY` | no | Older screens only. `run-relay.sh` ignores it unless `RELAY_USE_CLAUDE=1`; Docker uses it if set |
| `RELAY_CLAUDE_MODEL` | no | Claude model for the older screens |
| `RELAY_LIVE_URL` | no | Live address linked from the "API key not set" message |
| `PORT` | no | Port for `run-relay.sh`, default 3000 |
| `RELAY_DATA_DIR` | no | Where data files go when running without `run-relay.sh` or Docker settings |

### Without a key

The app starts and every screen works with no `.env` file. A banner says the key is not set, the browser's voice speaks,
and **basic commands** work. Free wording, open questions and judging answers in one's own words need the key.

Add `?demo=1` to a voice screen to type instead of speaking. Try:

| Screen | Say or type |
|---|---|
| `/teach/sharma?demo=1` | `आज मैंने फोटोसिंथेसिस पढ़ाया` · `कक्षा कैसी चल रही है` · `कमज़ोर बच्चे दिखाओ` · `रिया कैसी है` |
| `/call/riya?demo=1` | `मेरी बेटी कैसी है` · `गणित में कैसी है` · `हम कैसे साथ दें` · `धन्यवाद` |
| `/learn/riya?demo=1` | tap a choice · `समझ नहीं आया` · `चलो` · `बंद करो` |

The older screens at `/classic` need no key at all.

## Use it

Choose who you are on the first screen, by tapping or speaking.

| Screen | Address |
|---|---|
| Start (and reset the sample data) | `/relay?reset=1` |
| Teacher | `/teach/sharma` or `/teach/verma` |
| Child | `/learn/riya` |
| Parent | `/call/riya` |
| Older screens and guided demo | `/classic` |

- The screens start empty and show only what you ask for.
- To interrupt Relay while it speaks, tap the mic button or say "रुको", "stop", "बस" or "सर".
- Add `?demo=1` to a voice screen for a type box and tap choices, useful when there is no microphone.
- A walk-through of all three roles: [`docs/demo_script.md`](docs/demo_script.md).

## Put it online (optional)

[`render.yaml`](render.yaml) describes the app for [Render](https://render.com): choose **New → Blueprint**, pick this
repository, and type your `SARVAM_API_KEY` when asked (or leave it empty). On the free plan the app sleeps when unused,
so the first visit is slow, and saved data is lost on every restart. Anyone who opens a link with a key uses your credit.

## What Docker Compose does here

It is a **shortcut for installing and starting the app**. Relay is a single service: no separate database or other
containers. One command:

1. builds the web screens using Node,
2. installs the Python server and its libraries,
3. starts everything on port 3000,
4. passes the keys from your `.env` into the app.

So your computer needs only Docker, not Python or Node. [`Dockerfile`](Dockerfile) holds the build steps and
[`docker-compose.yml`](docker-compose.yml) says how to run the result.

| Command | Does |
|---|---|
| `docker compose up --build` | Build and start (use after pulling new code) |
| `docker compose up` | Start what was already built |
| `docker compose down` | Stop and remove the container, including saved sandbox data |

It does not put the app on the internet. It runs on your own computer. If you host it publicly with your key set,
visitors spend your credit, and the app has no rate limiting.

## If something goes wrong

| Problem | Try |
|---|---|
| It keeps asking you to repeat | Check the key in `.env`, then restart |
| It does not hear you | Use Chrome, allow the microphone, and open `localhost`. Browsers block the mic on a plain `http://` network address |
| It hears its own voice | Wear headphones |
| Port 3000 is busy | Stop the other program, or run `PORT=3001 ./run-relay.sh` |
| "Page not found" or a blank page without Docker | Run the `npm` build line in step 3 |
| Old data on screen | Open `/relay?reset=1` |

## How it works

```
Screen (speech to text in Chrome)
   → POST /api/agent/{role}/{id}
   → fixed rules for stop / close / no, otherwise Sarvam + teacher.md picks one action
   → the app does it: save a note, show a chart, mark an answer, explain
   → SQLite
```

The AI chooses the action. Marks, scores and charts are calculated by code from saved data. To change how the teacher
behaves, edit [`backend/relay/agent/teacher.md`](backend/relay/agent/teacher.md). More in
[`docs/architecture.md`](docs/architecture.md).

```
backend/relay/agent/      the one agent: decide, act, save
backend/relay/services/   teacher, child and parent features
backend/relay/engines/    rules: lesson, log parser, scoring
backend/relay/providers/  Sarvam and Claude
frontend/src/pages/relay/ voice screens
seed/                     curriculum, questions and sample data
```

FastAPI, SQLModel and SQLite serve a React, Vite and TypeScript app. Each browser gets its own copy of the data, removed
after 48 hours. API docs are at `/api/docs`.

Tests (no key needed):

```bash
.venv/bin/pip install -r backend/requirements-dev.txt
(cd backend && ../.venv/bin/python -m pytest)
```

[`docs/test_cases.md`](docs/test_cases.md) records checks against the real AI.

## Data and privacy

- Chrome's speech recognition sends microphone audio to Google to turn it into text.
- With a key set, spoken sentences (except instant commands such as "stop") go to Sarvam to be understood, and lines
  Relay speaks go to Sarvam to be turned into voice. **These can include a child's name and what the child said.**
- When Sarvam writes an open answer to a parent or a child's doubt, the child's name is replaced in that request.
- Saved data stays on the computer running the app.
- Use only made-up people. A real school would need consent and a data protection review first.

## Limits

- A hackathon prototype, not tried with children. AI answers can be wrong.
- The school, people and phone numbers are fictional. Last week's records and classmates are sample data.
- The child's ten lesson questions are fixed; they do not change with the teacher's note.
- Level practice is science only. Its Hindi questions were written for this build and need a teacher's review.
- Safety rules catch known phrasings and what the AI notices. They can miss things and are not a safeguarding system.
- Messages and homework stay inside the app. No call or WhatsApp message is sent, and nobody is alerted outside it.
- The demo covers one day, Monday 30 November 2026.

## Older screens (`/classic`)

The first version, with a guided three-phone demo (**▶ Guided demo**), runs without any API key. It covers the teacher
log, homework, the *Understanding Call* and a morning class report.

The call keeps the best evidence for each concept: explains 1.00, recalls 0.80, with a prompt 0.60, with a hint 0.35,
from two choices 0.20; today's new concepts weigh double. See
[`docs/understanding_call.md`](docs/understanding_call.md). This is a transparent rubric, not a validated assessment.
`seed/sci7_ch10_relay.json` was written for this build and needs a teacher's review before real use. NCERT question
stems are paraphrased; production use needs permission or licensed content.

## Built by voice with Wispr Flow

The hackathon asks teams to direct the build by voice with **Wispr Flow**.

<!-- TEAM: before submitting, replace this comment with how you actually used Wispr Flow (which instructions you dictated, a screenshot or two). -->
