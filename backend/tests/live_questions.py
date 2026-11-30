"""Asks the real AI questions through a running app and checks the kind of answer. Costs Sarvam credit, so it is run by hand:

    .venv/bin/python backend/tests/live_questions.py http://127.0.0.1:3000

Unit tests replace the AI, so only this shows whether the real one chooses correctly.
"""
import sys

import httpx

NONE = "no data"
CASES = {"parent": [
    ("overall", "मेरी बेटी कैसी है"), ("overall", "मेरा बच्चा पढ़ाई में कैसा है"), ("overall", "how is my child doing in studies"),
    ("overall", "पढ़ाई कैसी चल रही है उसकी"), ("math", "गणित में कैसी है"), ("overall", "नहीं मुझे बताइए वो पढ़ाई में कैसी है"),
    (NONE, "उसे हिंदी में कितने नंबर मिले"), (NONE, "क्या वो क्लास में दोस्त बनाती है"), (NONE, "what did she eat in school today"),
    (NONE, "अंग्रेज़ी में कैसी है"), (NONE, "स्कूल बस कितने बजे आती है"), (NONE, "उसकी लंबाई कितनी बढ़ी है"),
    (NONE, "अगली छुट्टी कब है"), (NONE, "is she wearing her uniform properly"), (NONE, "क्लास में कौन सी सीट पर बैठती है")],
    "teacher": [(NONE, "स्कूल बस कितने बजे आती है"), (NONE, "हिंदी में क्लास कैसी चल रही है"), (NONE, "what is the attendance today"),
                (NONE, "which child's birthday is this week")]}

app = httpx.Client(base_url=sys.argv[1] + "/api", timeout=40)
app.post("/demo/reset")
failed = total = 0
for role, cases in CASES.items():
    history, last = [], ""
    for want, said in cases:
        body = {"said": said, "history": history, "last": last}
        res = app.post(f"/agent/{role}/{'riya' if role == 'parent' else 'sharma'}", json=body).json()
        text = res.get("answer") or res.get("say", "")
        got = NONE if "जानकारी मेरे पास नहीं" in text else res.get("intent") or res.get("action")
        total += 1
        failed += got != want
        print(("ok  " if got == want else "FAIL"), role, f"{said!r}: wanted {want}, got {got} ({res.get('by')})")
        history, last = (history + [{"q": said, "a": text[:200], "intent": res.get("intent")}])[-4:], text[:300]
print(f"{total - failed} / {total} passed")
sys.exit(1 if failed else 0)
