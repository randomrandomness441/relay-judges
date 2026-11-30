---
name: verify-relay
description: Run the Relay app and check its basic features end to end. Use when asked to run, launch, start, test, smoke-test or verify Relay, before committing or submitting changes, or before saying that something works.
---

# Verify Relay end to end

## Rules for reporting
- Say "works" only for what was run in this session. Quote the real counts from the output.
- List everything that was skipped or not covered (see the last section).
- If a check fails, show its output. Do not edit a check to make it pass without telling the user.
- Do not fix app code unless asked. Report the problem with `file:line`.

## 1. Automated check (always)
From the repo root:

```bash
bash .claude/skills/verify-relay/verify.sh
```

It installs dependencies, runs pytest, builds the frontend, starts a keyless server on port 3199 with a
temporary data folder, runs `smoke.py` over HTTP, scans the server log, and stops the server.
Needs `uv` or `python3.12`, Node 22, and network access for the first install.

`smoke.py` covers: app and assets served, the manual teacher > parent > child > report flow, pause and
resume, Maths log-only, sandbox isolation and reset, and all six guided-demo scenarios. It asserts Riya 64%,
Aman 3% and 26/30 finished.

## 2. Run the app for a person

```bash
cd backend && env -u ANTHROPIC_API_KEY -u SARVAM_API_KEY ../.venv/bin/uvicorn relay.main:app --port 3000
```

Run it in the background, then open http://localhost:3000. Build the frontend first (step 1 does).
With Docker (a hard requirement in `BUILD_PROMPT.md`): `docker compose up --build`, then
`python3 .claude/skills/verify-relay/smoke.py http://127.0.0.1:3000`.

## 3. Browser check (after UI changes, and before submission)
The script never renders a screen. In Chrome, take a screenshot at each step and look at it:

1. `/` shows "Demo mode · no keys needed" and the Guided demo button.
2. `/demo`: press the yellow button through all scenes to Recap. All three phones must show content.
3. Reset from the demo controls, then by hand:
   - `/teacher/sharma/log/7B`: **type** a log, confirm, send homework.
   - `/student/riya`: start, then finish all three legs with "Use sample answer". In Leg 2, a missed idea
     shows a story and a "Try again in English" button.
   - `/parent/g_riya?text=1`: voice note present.
   - Set the clock to next day, then `/teacher/sharma/report/7B` and `/teacher/sharma/classes/7B`.
4. Check the console for errors.

## Not covered by any of the above
Say so in the report unless you checked it separately:
- `docker compose up` on a fresh clone (when Docker is not installed)
- Real microphone input and spoken audio output
- AI mode with real Claude or Sarvam keys (costs money; ask first)
- Narrow / mobile screen layout
