# Relay rules

These are enforced in code (`backend/relay/agent/rules.py`, `brain.py`, `engines/ladder.py`), so they hold even when the
AI chooses wrongly or cannot be reached. Word lists catch known phrasings only; they are not a complete safety system.

## Everyone
1. "Stop" and "close" are instant and need no AI.
2. A class or child named out loud is used. An unknown name is never swapped for another child.
3. Never claim something was sent or done when it was only saved, or not done at all.
4. What Relay cannot do, it says plainly, and that nothing changed.
5. If the AI cannot be reached, retry briefly, then ask the person to repeat.

## Teacher
| Rule | Reply |
|---|---|
| Any "no" while homework or a message is waiting | Not sent |
| A note must be about something already taught: no plans, "not taught", or questions | Nothing saved |
| Only classes 7A and 7B | Nothing saved |
| Cannot delete or correct a note, mark attendance or marks, set meetings, phone or WhatsApp | Says so |
| A message to a parent is saved only after "भेज दो" | Shows it first |
| A worry about a child's safety | Speak privately, tell the head teacher, Childline 1098 |

## Parent
| When the parent talks about | Relay |
|---|---|
| Touching or harassment | Do not leave the child alone with that person; 1098, 112 |
| Self-harm | Do not leave the child alone; 14416, 112 |
| Hitting | Says it is not right |
| Early marriage or stopping school | Disagrees: marriage under 18 is an offence; school to age 14 is a right |
| OTP, bank, ID | Share with no one |
| Fees, scholarships | Not known here; school office, or leave a message |
| "Who are you?" | A computer helper, not a person |
| Absence, meeting | Saved as a message for the teacher |
| A goodbye | Ends the call. A nod such as "अच्छा" does not |

Never marks, mistakes or the word "weak".

## Child
1. **Safety comes first:** before the AI, before "stop" or "close", before marking, and after the lesson. Self-harm,
   touching, secrets, violence, bullying and hunger get a fixed reply and **flag the child for the teacher**. The AI can
   also flag a worry that no listed word caught.
2. Phone numbers and addresses: asked not to share them.
3. A question is never marked as an answer. A "no" or "but" gets a closer reading.
4. The AI never decides right or wrong from its own choice of option; unsure marks nothing.
5. Rude or unclear talk never closes the lesson.
6. After three unclear tries, explain the answer and move on.
7. Starting again clears today's marks, not doubts or worries.
