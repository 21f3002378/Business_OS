# Sprint 8 report: speaking, trust, and a test that still waits for its owners

**Sprint:** 8 of 11 (design week 10), 2026-12-14. Board: [sprints/sprint-08.md](../sprints/sprint-08.md).
**Goal:** three people try the app on Mohit's laptop, each with a sample of their own business, and we learn what does not
work for them.
**Checkpoint:** the full demo works once, from start to end, on Mohit's laptop with the real model. **Met.**
**The goal itself is not met yet:** the tests are prepared, but no owner has used the app so far.

## Result in one paragraph

18 of 19 tasks are done and nothing was cut. An owner can now speak instead of type, in Hindi or English, and have a request
read aloud. The owner can give an employee a little more freedom, one step at a time and up to an amount, and sees what was
done without asking. On **Company** it is visible who takes part in a process and in which order. The full demo is written
down and was played once. Mohit tried the new parts himself and all of them worked for him. He gave his sample software
company **2 to 3 of 5**, mostly because he cannot talk to the CEO like to a person. One task is open: the tests with the three
owners (S8-16).

## What was done

| Area | Done |
| --- | --- |
| Hindi and Hinglish (S8-02, S8-06) | The Company Builder understands them, and businesses that have not started yet. Spoken numbers like "das percent kam" are read right or asked again |
| Speaking and listening (S8-03 to S8-05) | A microphone at four boxes, only in sample companies. "Listen" reads a card in Hindi or English. Nothing is approved by voice |
| Trust levels (S8-07, S8-08) | Asks me; does it and tells me; does it. Only the owner raises one. Down is one click |
| Done without asking (S8-09) | On the home screen and in the morning brief, until the owner has seen it |
| Process lens, performance (S8-10, S8-11) | Who takes part in a process, numbered. Results of an employee, shown from 5 cases on |
| The owner tests, prepared (S8-12, S8-13, S8-15) | Three logins, a guide in Hinglish, a page for the answers, all three played through by Claude |
| Demo and talk (S8-14, S8-18) | [Demo script](../demo-script.md), about 9 minutes. [List for the talk](../talks/before-sprint-9.md) with pictures |
| Checks (S8-17) | 1665 backend and 341 frontend tests (1560 and 305 after sprint 7). CI also checks that a trusted employee asks above the amount |

## Measured

| Check | Needed | Result |
| --- | --- | --- |
| Company Builder: 8 new descriptions, with the 20 old ones | 7 of the 8 | **All 28, twice** |
| Speaking: sentences that can be used | 5 of 6 | **6 of 6**, in Chrome |
| Realism, by three owners | 4 of 5 on average | **Not measured.** Mohit alone, for a sample software company: 2 to 3 |

I wrote the descriptions myself, and only Mohit's voice was tried. Both say little about other people.

## What Mohit saw

| He tried | Result |
| --- | --- |
| Speaking a business, and a change ("wax aadha kar do") | Worked. The restock went from ₹40,449 to ₹30,209, and he approved it |
| Listening in Hindi | First missing, then repaired, then clear |
| Trust for Aditi, up to an amount | Worked. ₹10,000 is the right amount for him; my example in the app says ₹20,000 |
| The sample software company "newhit" | **2 to 3 of 5** |

What he missed: a conversation with the CEO who helps to decide; a room for each employee; seeing what employees say to each
other; employees who team up; several developers with skills, a scrum master, a manager or HR.

## Not done, or worth knowing

- **The three owner tests (S8-16).** They should happen before the talk, because what the owners say may change the plan.
  *Added later on 2026-12-14: done, see [what the owners found](../research/owner-tests/findings.md) (D88).*
- **Speaking was tried on this laptop only.** Not on a phone. The sound goes to Google (Chrome) or Microsoft (Edge). On an iPhone it
  is Apple, and our text does not say so yet.
- **Small words are misheard now and then,** and once an amount. So the owner must read the box before sending.
- **The amount of a trust level counts for each order,** not for a day. Several small orders can add up to more.
- **Two employees can ask to remind the same customer** when the owner hires a second one for reminders.
- **The app itself is still in English.**
- **Nothing is on the internet.** The deploy is on the first day of sprint 10 (D77).

The last four points and the iPhone text are candidates for sprint 9.

## Problems found and fixed

- **"Listen in Hindi" was missing in Chrome** on the first page after its start. Chrome knows only some voices at that moment. The
  app now looks again.
- **After "Prepare a restock" he did not know where the answer comes.** The profile now says it, with a link to Overview.
- **"Do it and tell me" told nobody.** It does now.
- **"Rohan asks you" stood over work that Rohan had done alone.** Now it says that it was done without asking.

## Retro

**Went well.** Mohit's own review found what all tests had missed: the missing voice, the lost way to Overview and, most
important, that buttons alone do not feel like a company.

**Slowed us down.** Backend and frontend tests cannot run at the same time on this laptop, or they time out.

**To do better.** The chat with the CEO stood in the approved design and was never built, and no board said so. Before sprint 9,
compare design-v3 with the app once and list what is missing.

**Not measured.** Mohit's own hours, and the exact cost of the AI. The measuring was planned at about 4 cents.

## Sprint 9 preview: first the talk, then the plan

*Added later on 2026-12-14: the talk is held. The plan is now the [roadmap](../roadmap.md) with the board of [sprint 9](../sprints/sprint-09.md).*

**Nothing of sprint 9 is decided** (D86). It starts with the [talk](../talks/before-sprint-9.md). Candidates, with guessed hours:

| Candidate | Hours | My recommendation |
| --- | --- | --- |
| Layout of every screen (D44) | about 14, more if Mohit wants another look | Sprint 9, first |
| A conversation with the CEO | 15 | Sprint 9 |
| A room for each employee, with the real conversations | 13 | Sprint 9 |
| What the owners find, and the small points above | 5 or more | Sprint 9 |
| Hardening: 30 test stories, tricky texts, limits, login and backups for an open address, the demo five times | a full sprint | **The question of the talk:** it does not fit next to the rest. Either one more sprint before the deploy, or less of the above |

**Moved behind sprint 10, as Mohit wished:** see "Sprint 11" in the [roadmap](../roadmap.md).

## For Mohit, before the talk

1. **The three owner tests,** 45 minutes each, with the [guide](../research/owner-tests/test-guide.md). Tell Claude 15 minutes before the
   first one.
2. **The layout.** Go through the [12 pictures](../talks/before-sprint-9.md) and note for each: keep, change or remove. Bring two or three
   apps or websites whose look you like. A sketch on paper is welcome.
3. **The date of the competition.** It decides whether one more sprint fits.

## Prompt for sprint 9

*Replaced on 2026-12-14: use the prompt at the end of the [board of sprint 9](../sprints/sprint-09.md). The rules below moved to
[start-a-sprint.md](../start-a-sprint.md).*

```text
Start sprint 9 of BusinessOS. Work like a scrum master, as you did in sprints 1 to 8. This sprint starts with a talk,
not with code.

Repo: C:\vscoding\Business_OS\Business_OS. First check that sprint-08 is merged into main. If it is, create the
branch sprint-09 from main. If it is not, stop and tell me.

Read first: AGENTS.md, plan/README.md, plan/conventions.md, plan/decisions.md, plan/reports/sprint-08-report.md,
plan/talks/before-sprint-9.md, plan/roadmap.md, plan/research/sprint-briefs/sprint-09.md, plan/demo-script.md, and
plan/design-v3.md sections 5, 8, 11 and 12.

Steps:
1. Compare plan/design-v3.md with the app and list what was planned and never built. Keep it short.
2. Ask me whether the three owner tests happened. If they did, ask for my notes and sort them: sprint 9, later, or no.
   If not, ask me when they happen.
3. Hold the talk with me, one subject at a time, in plan/talks/before-sprint-9.md:
   a) The layout of every screen. I have not told you my wishes yet, so ask me first, then show me two or three simple
      drafts I can look at. Build nothing before I chose one.
   b) The conversation with the CEO, the rooms of the employees and what they say to each other.
   c) What goes into sprint 9, what goes to sprint 11, and whether the hardening gets a sprint of its own before the
      deploy. Ask me for the date of the competition.
   Write down what I decide in plan/decisions.md and plan/roadmap.md.
4. Then write the board plan/sprints/sprint-09.md with tasks, acceptance checks, hours, what to cut first, and your
   questions with a recommendation for each. Wait for my agreement.
5. Build with tests. Run everything yourself (database, Redis in WSL, backend, frontend, worker, beat) and check it in
   the browser, on a laptop and on a phone width.
6. Commit and push after each finished part, only when all checks pass, and check that CI is green. Do not merge into
   main before I say so.
7. Then give me a short list of what to try. I tell you what I saw.
8. At the end write plan/reports/sprint-09-report.md with the preview of the next sprint, tell me what to review, and
   give me the next prompt.

Rules:
- The owner talks to the CEO or another top post, not to the employees below (D43).
- Models: the cheapest Claude model with little thinking does the daily work; .env already chooses it (D56, D76). Gemini's
  small model is the free choice (routes.json). Build with the stand-in model, and use Claude only when a real answer
  is needed. Tell me before you use a more expensive model, and what it will cost. I have 25 dollars of credit (D55).
- .env keeps 100 model calls a day for daily work. For your own measuring with the cheapest model you may use more (D75).
  The limits on cost stay.
- The model only reads, chooses from lists and writes sentences. Code calculates every amount and date, and decides what
  an employee may do (D31, D46, D58). Nothing is approved by voice (D81) or by a sentence in a chat.
- Names of departments are fixed (D60). An AI employee only exists if it can really work (D59). Never show invented work
  or invented conversations.
- A trust level never goes up by itself; only the owner changes it (D82).
- Not part of this sprint unless I decide it in the talk: everything under "Sprint 11" in the roadmap, and Docker and
  Railway (D77).
- Billing at Google stays off. Gemini gets sample companies only. Claude gets a real company only after its owner agreed in
  the app (D68).
- Secrets: never print, log or commit the keys. Model names go in configuration, never in code.
- Automated tests and CI never call a real model.
- Research findings are proposals, not requirements (D16). Record new decisions in plan/decisions.md.
- No real money, orders or messages leave the app.
- The repo is public. Never commit names of the owners, the audio, the transcripts, filled answer pages or .env.
- Ask me before anything that costs money.
- Do not touch the databases Business_OS and mentoring_db, or the companies "Mohit kumar" and "xtream software". Use
  businessos, businessos_test and sample companies only.
- Use simple words with me.
```
