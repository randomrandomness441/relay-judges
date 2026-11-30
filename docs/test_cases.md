# Relay test cases, from what you asked for

Run on 30 Nov 2026, about 8:22 PM IST, against the running app on port 3000 with real Sarvam.
Words were sent as text to the server. **No real microphone or screen was used.**
Child cases start after question 1, so the lesson is on question 2. Parent "no/stop" cases follow a question from Relay.

**First run: 14 pass, 14 fail.** The tables below record that run.

**After the one-agent rebuild (about 8:36 PM): all 28 pass** at the server. 28 new wordings: 27 pass; one run to run
miss is "उसका पढ़ने में दिल नहीं लगता" (general report instead of talking about the worry). The AI's choice can vary.

## Teacher: 6 of 10 pass
| # | You say | Expected | Result | What happened |
|---|---|---|---|---|
| T1 | 7A class, add this note | Asks for the note, 7A | **FAIL** | Showed the 7A chart |
| T2 | 7A class add this note, write summary | Asks for the note, 7A | pass | |
| T3 | I am 7A science class, adding audio for the summary | Asks for the note, 7A | pass | |
| T4 | क्लास सेवन ए में यह नोट जोड़ दो | Asks for the note, 7A | **FAIL** | Showed the 7A chart |
| T5 | 7A क्लास का समरी लिखो: आज फोटोसिंथेसिस | Saves the note | **FAIL** | Asked what was taught; ignored the content given |
| T6 | add a note for 7A that we did photosynthesis today | Saves the note | **FAIL** | Showed today's homework status |
| T7 | I have taught photosynthesis | Saves the note | pass | |
| T8 | show me how the students in my class are doing | Class chart | pass | |
| T9 | show me the weakest students | List | pass | |
| T10 | इनके लिए होमवर्क तैयार करो | Homework draft | pass | |

## Parent: 4 of 8 pass
| # | You say | Expected | Result | What happened |
|---|---|---|---|---|
| P1 | मेरी बेटी कैसी है? | Progress with picture | pass | |
| P2 | रिया गणित में कैसी है? | Maths only | pass | |
| P3 | उसके कमज़ोर विषय कौन से हैं? | Both subjects, kind | pass | |
| P4 | हम उसे कैसे सपोर्ट करें? | How to support | pass | |
| P5 | नहीं (after "anything about home?") | Call ends | **FAIL** | Talked about Ria again |
| P6 | रुको | Stops | **FAIL** | Talked about Ria again |
| P7 | stop | Stops | **FAIL** | Talked about Ria again |
| P8 | बस, और कुछ नहीं | Call ends | **FAIL** | Talked about Ria again |

P5 was sent to the server. On screen, the same words also go to the server after such a question.

## Child: 4 of 10 pass
| # | You say | Expected | Result | What happened |
|---|---|---|---|---|
| C1 | I am confused, explain simply with an example | Example, "any question?", same question | pass | |
| C2 | पत्ता हरा क्यों होता है? | Answer, same question | pass | |
| C3 | मुझे आज गणित पढ़ना है | Finish this part first | pass | |
| C4 | मैं गणित में कैसी हूँ? | Tells progress | pass | |
| C5 | रुको | Stops and waits | **FAIL** | "Let's focus on the plant", asked again |
| C6 | stop | Stops and waits | **FAIL** | Same |
| C7 | एक मिनट रुकिए सर | Stops and waits | **FAIL** | Carried on |
| C8 | बंद करो | Lesson ends | **FAIL** at server | Carried on. The screen closes only if the app is named |
| C9 | wait, I did not get that | Explains again | **FAIL** | Said the child was confused, carried on |
| C10 | दोबारा बोलिए | Repeats | **FAIL** at server | The screen repeats this one itself, so check on screen |

## Not tested at all
These live in the screens or need real audio. No automated test covers them.

| # | Case |
|---|---|
| S1 | Saying "stop" aloud while Relay is speaking, with your microphone |
| S2 | Tapping the mic button while Relay is speaking |
| S3 | The app closing after "close the app" or "no" |
| S4 | Child lesson starting by itself, and moving from science to maths |
| S5 | Notification appearing after a saved note |
| S6 | Voice quality, mishearing, phone layout |
