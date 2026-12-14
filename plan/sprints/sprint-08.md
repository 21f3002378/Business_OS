# Sprint 8: Speaking, trust, and a test with three owners

**Status:** closed by Mohit on 2026-12-14, see the [report](../reports/sprint-08-report.md). 18 of 19 tasks are done; the owner tests
(S8-16) move to before the talk for sprint 9 (D87). Mohit agreed with all recommendations on 2026-12-14, except the days of the tests: all three owners come on
the first day. Decisions D77 to D85.
**Length:** one week. The tasks below add up to about 50 hours; sprint 7 was planned at 52 and nothing was cut. "What to
cut first" says what goes if it is too much.
**Branch:** `sprint-08`, from `main` after `sprint-07` was merged.
**Goal:** three people try the app on Mohit's laptop, each with a sample of their own business, and we learn what does not
work for them.
**Checkpoint (design-v3 §14):** the full demo works once, from start to end, on Mohit's laptop with the real model.

Before starting, read `plan/README.md`, `plan/conventions.md`, design-v3 sections 5, 11 and 12, and
`plan/research/sprint-briefs/sprint-08.md` (input, not requirements: D16).

## What changed before planning

Mohit moved **Docker and Railway out of this sprint** into sprint 10. The three owners use his laptop, and the competition
asks for no public link. This changes D15 and D17. CI keeps building and starting the online version on every push.

**My proposal for the date:** the first day of sprint 10, not the end, because a first deploy often brings surprises. What an
open address needs (login, limits, backups) is looked at in sprint 9.

## What is ready

| What | State |
| --- | --- |
| `sprint-07` in `main` | Merged on 2026-12-14 |
| Docker, Railway | Not needed now |
| Three owners | Ready. All understand Hindi and English, so the test is in Hinglish |
| Chrome and Edge, PostgreSQL, Redis | On the laptop |
| A microphone and a Hindi voice on the laptop | Not checked yet (S8-03) |

| Owner | Who | What this test can show | What it cannot show |
| --- | --- | --- | --- |
| 1 | Art, craft and candles. The same person as O3 in the interviews | Restock, approvals, trust, speaking instead of typing | Nothing new about her routine; we know it already |
| 2 | IT service company, starting up, no revenue yet | Enquiry, quote, job, invoice | What clients really pay, or how late |
| 3 | Wants to start a business, has not started | Does an idea become a company that makes sense? | Any real habit or limit |

Only Owner 1 runs a business today. So this test says a lot about **using the app**, and little about **how owners work**. The
limits in rupees, the payment in parts and the 15 days stay guesses, unless Owner 1 knows them. One more owner with a running
shop or service firm would help most, also later.

## What the code showed

Three things must be repaired before anybody tests:

1. **"Do it and tell me" tells nobody.** The rule can be chosen, and the work is done, but it stands only on the page Decisions.
   The home screen and the morning brief say nothing. Trust is worth little without this.
2. **The Company Builder was never tested with Hindi,** neither in Hindi letters nor in Hinglish. Only the enquiries were.
3. **It was never tested with a business that does not exist yet:** "I want to start ..." instead of "I make ...".

## What Mohit will see at the end

1. Next to the boxes where an owner writes stands a **microphone**. He chooses Hindi or English, speaks, and the words appear.
   He can correct them before he sends them.
2. A card in **Needs you** has a button **Listen**. It reads aloud what is asked, what it costs and what cash is left, in
   Hindi or English.
3. In the profile of an employee he can give **a little more freedom** for one kind of work, and take it back.
4. What was done without asking stands on the home screen and in the morning brief.
5. On **Company** he picks a process, such as Restock, and sees who takes part and in which order.
6. Three tests are prepared: what each owner does, what he asks, and a page for the answers.

## Decisions (agreed)

Questions 1 to 3 are the three points at the end of the sprint 7 report.

### Question 1. What comes first?

**Recommendation: repairs, then speaking, then trust levels, then the process lens, then performance.** Two of three
interviews were mostly in Hindi, and Owner 1 cannot use a computer. The roadmap cuts trust levels before voice anyway; this
only moves the process lens behind both.

### Question 2. Do the owners use real records?

**Recommendation: no.** Each describes the real business or idea, but as a sample with made-up records. They name no real
customers and no phone numbers. Before the start you tell them that the text goes to an AI service (Claude).

### Question 3. Who gets a login?

**Recommendation: I make three logins on your laptop, one for each owner.** Then nobody sees your companies or those of another
owner. You log them in. Nobody can make an account alone, as today.

### Question 4. How does speaking work?

Claude cannot listen to sound. There are three ways:

| Way | Cost | Good | Bad |
| --- | --- | --- | --- |
| **A. The browser listens** (Chrome or Edge) | Free | A button in the app, Hindi and English | Usually the sound goes to a server of the browser's maker ([MDN](https://developer.mozilla.org/docs/Web/API/Web_Speech_API/Using_the_Web_Speech_API)) |
| **B. Windows listens** (keys Win + H) | Free | Works today in every text box, nothing to build | Not part of the app. It [also goes online](https://support.microsoft.com/windows/speech-voice-activation-inking-typing-and-privacy-149e0e60-7c93-dedd-a0d8-5731b71a4fef) |
| **C. A model on the laptop** | Free | Nothing leaves the laptop | Too slow here, as the interviews showed |

**Recommendation: A, and B if A fails.** The page says where the sound goes before the first use, and listening starts only
with a click. **Only in sample companies** for now. I have not found a clear statement that Hindi works well, so I try it
first. **For this I need you for 10 minutes:** I cannot speak into your microphone.

### Question 5. May an owner approve by voice?

**Recommendation: no.** The app reads the card aloud, and the owner clicks. A word that was heard wrongly must never order
something.

### Question 6. What are the trust levels?

**Recommendation: three steps, for each employee and each kind of work:**

| Step | Meaning |
| --- | --- |
| 1. **Asks me** | As today, and always the start |
| 2. **Does it and tells me** | Only up to an amount you set. Above it, the employee asks |
| 3. **Does it** | Also only up to an amount. It stands under Decisions |

- **One step up at a time, and only by you.** Before you decide, the app shows the record: how often you approved, changed or
  said no, and what you marked as wrong.
- **Down goes in one click,** to any step.
- **The app never proposes more trust.**
- **An amount is needed** where money is spent. There is no suggestion from us, because no owner has confirmed one.
- **Hiring is always asked** (D49), and so is everything on probation (D48).

**One thing to know:** in a restock and a quote, Aditi asks you, not the colleagues (D43). So the trust for orders and quotes
belongs to **Aditi**, the trust for invoices and reminders to **Rohan**. The app sends nothing, so "does it" for a quote
means only that it is ready without your yes.

The steps use the rules we have. The page **Rules** stays, for everybody at once; a rule for one employee wins over it, but
the lower amount always counts.

### Question 7. Where do the answers of the owners go?

**Recommendation: on a printed page, not in the app.** It has no name, only "Owner 1". Filled pages stay in a folder outside
the repository. Into the repository goes only what we learned. **No recording:** notes are enough, and people speak more
freely.

### Question 8. When are the tests?

**Decided: all three on 14 December (D85).** The recommendation below was not taken. What this means: the owners do not see
trust levels, the process lens and performance, and there is little time to repair something between two owners.

**Recommendation: on the last three days, one owner a day, 45 minutes each.** First Owner 3, because an idea needs the least
from the app; then Owner 2; Owner 1 last, because she is the most important and then gets the best version. **You** sit with
them; I prepare everything and look at what was saved afterwards. **Please tell me three dates.** If one does not fit this
week, the sprint still ends, and that test goes into sprint 9.

### Question 9. How do we know that it is good enough?

| Check | Good enough if |
| --- | --- |
| Company Builder, **8 new descriptions**: Hindi letters, Hinglish, businesses that have not started, a young IT firm. Three stay aside until the measuring | 7 of 8 complete, none with a wrong department, no limit missed |
| Speaking: you say **6 sentences**, three in Hindi, three mixed | 5 of 6 can be used after correcting at most two words |
| The three owners | Realism 4 of 5 on average, and nothing important missing (design-v3 §12). With three people this is a hint, not a proof |

If the Builder misses the bar, I improve the question first. A better model only after your yes, with its price.

### Question 10. Calls

**I need about 90 real calls with the cheapest model, about 4 cents.** For my own measuring I may go above 100 a day (D75).
The tests need about 15 calls for each owner, so the limit of 100 is enough if only one owner comes each day. `.env`
stays as it is.

## What to cut first

In this order:

| Order | Cut | Saves | What remains |
| --- | --- | --- | --- |
| 1 | Performance in the profile (S8-11) | 2.5 h | The record of the employee, as today |
| 2 | Process lens (S8-10) | 4 h | "What is going on" shows the steps while they run |
| 3 | "Listen" in Hindi (part of S8-05) | 1.5 h | "Listen" in English |
| 4 | Screen for trust levels (S8-08) | 4 h | The page Rules, for everybody at once |

**Never cut:** the three repairs, the prepared tests, the demo from start to end.

**The order of work protects the tests:** what an owner touches comes first. Because all tests are on day 1 (D85), everything
else comes after them.

## Smaller choices

| Choice | Reason |
| --- | --- |
| **The app stays in English.** Only "Listen" speaks Hindi | Translating every screen is a sprint of its own. The tests show how much it is needed |
| **Code writes the sentences that are read aloud,** from the numbers of the card. No model | A wrong amount must never be spoken (D31) |
| **Spoken words always land in the text box first** | The owner sees what was understood |
| **No new table for trust levels.** They are rules for one employee (D35) | The rules for one employee exist and are tested |
| **Nothing changes in existing companies** | design-v3 §3 |
| **The "full demo" is written down,** minute by minute | Sprint 9 needs it five times in a row |

## Order of work

Each part ends green, then is committed and pushed, and CI is checked before the next part starts.

1. Decisions: S8-01.
2. Before the owners come: S8-03, S8-02, S8-12, S8-13, S8-04, S8-06, and a rehearsal (S8-15). S8-05 if there is time.
3. The tests: S8-16.
4. Trust: S8-09, S8-07, S8-08.
5. Process lens and performance: S8-10, S8-11.
6. The full demo: S8-14.
7. Delivery and report: S8-17 to S8-19.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible;
`ruff check`, `ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board
status changes in the same commit.

## Board

Mark Status as To do, In progress, Done or Blocked, in the same commit as the work. Hours are estimates and include tests.

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S8-01 | Plan | Record the agreed answers in `decisions.md`; move the deploy in the roadmap, `plan/README.md` and `infra/deploy.md` | Decisions numbered from D77; no file says that the deploy is in sprint 8, except old decisions and reports | 1 | Done (D77 to D85) |
| S8-02 | Backend | **The Company Builder reads Hindi, Hinglish and plans.** 8 new test descriptions | The bar of Question 9. Words in Hindi letters are checked against the text as strictly as English ones. The proposal does not say that a planned business already runs (tests, and real runs) | 4 | Done: 28 of 28 twice, the 8 new ones among them |
| S8-03 | Review | **Try the microphone and the voices** in Chrome and Edge, with Mohit | Question 4 is answered with 6 real sentences; which browser the tests use is written here | 1 | Done: 6 of 6 sentences usable (bar: 5 of 6), in **Chrome**, which also has a Hindi voice. Two needed another try; one amount was heard wrongly at first, so the owner must read the box before sending |
| S8-04 | Frontend | **The microphone** at the boxes for the business, an enquiry, "Change" and hiring | Words land in the box and can be corrected; nothing is sent alone; it says where the sound goes before the first use; not in real companies; no microphone or no permission is said in plain words (tests) | 5 | Done: Mohit spoke a business and a change, and both were used |
| S8-05 | Full stack | **Listen:** a card is read aloud in Hindi or English | Says who asks, what for, the amount, the cash left and every warning; the numbers equal the card; stops with one click; staff cannot hear amounts (D29) (tests) | 4 | Done: heard in Hindi. Mohit's review found that Chrome forgets the Hindi voice on the first page after its start; repaired |
| S8-06 | Backend | **Spoken numbers:** "saat page", "सात", "das percent kam", "पाँच हज़ार" | Read right in an enquiry and in "Change", or asked again; never guessed (tests) | 2 | Done |
| S8-07 | Backend | **Trust levels:** one step up for one employee and one kind of work | Never two steps at once, never by an employee, a model or the app itself; needs an amount where money is spent; not on probation, not for hiring; in the audit log with the record of that day; pressed twice counts once; isolation test (tests) | 3 | Done: `services/trust.py`. A rule for one employee cannot skip a step on the page Rules either |
| S8-08 | Frontend | **Trust levels in the profile** | The record stands above the button; down is as easy as up; it says clearly what will happen without asking (tests) | 4 | Done |
| S8-09 | Full stack | **"Done without asking"** on the home screen and in the morning brief | Everything done by the rule "do it and tell me" appears until the owner has seen it; staff see no amounts (tests) | 3 | Done: also in the morning brief. Work from before this change is not told |
| S8-10 | Frontend | **Process lens** on Company: choose a process, see who takes part, numbered | Also when nothing runs; others are dimmed, not hidden; works on a phone; readable without colours (tests) | 4 | Done |
| S8-11 | Full stack | **Performance** in the profile: finished, approved at once, marked right, cost of the AI this month | Numbers equal the records; nothing is shown where there is too little to say (tests) | 2.5 | Done: shown from 5 cases on |
| S8-12 | Infra | **Three logins and a clean start** for the tests | Each tester sees only their own companies; the steps are written down; no password in the repository | 1 | Done: steps in the test guide |
| S8-13 | Review | **The test, written down** in Hinglish: what each owner does, what we ask, and a page for the answers | One plan for each owner, at most 45 minutes; Owner 1 is not asked again what O3 told us; fits on paper; no names | 3 | Done: [guide](../research/owner-tests/test-guide.md), [answer page](../research/owner-tests/answer-page.html) |
| S8-14 | Review | **The full demo, written down,** and played once in the browser with the real model | **The checkpoint.** Every step works, with the time it took | 3 | Done: [demo script](../demo-script.md). **Checkpoint reached on 2026-12-14** |
| S8-15 | Review | **Rehearsal:** I play all three tests from start to end | What breaks is repaired before the first owner comes | 2.5 | Done in Edge with the real model. Nothing had to be repaired after the changes of S8-02 and S8-06 |
| S8-16 | Review | **The three tests.** Mohit sits with the owners; I sort what came out | What went wrong, what was missing, points for realism. Each finding is a task for sprint 9 or a written "no" | 2 | **Done after the sprint, on 2026-12-14** (D87, D88). Owner 1: 3 of 5, Owner 2: 4 of 5, so 3.5 and not the 4 of D84. Mohit spoke in place of Owner 3, without a new test. [What they found](../research/owner-tests/findings.md) |
| S8-17 | Infra | **In CI:** a trusted employee acts within the amount and asks above it, through the production server; README updated | CI fails if something is done above the amount, or done without being told | 1.5 | Done: `.github/check_trust.py` |
| S8-18 | Plan | **A short list for the talk before sprint 9:** layout (D44), choosing the AI (D57), sub-companies (D62) | Pictures of every screen, made from samples; for each point what we know, choices and a recommendation | 2 | Done: [list for the talk](../talks/before-sprint-9.md) |
| S8-19 | Review | `plan/reports/sprint-08-report.md`: done, not done, what the owners said, sprint 9 preview, and the prompt | CI green on the last commit | 1 | Done: [report](../reports/sprint-08-report.md) |

## What I need from Mohit

| What | When | How long |
| --- | --- | --- |
| Agreement with this board | Now | |
| Speaking 6 sentences into the laptop (S8-03) | Day 1 or 2 | 10 minutes |
| Sitting with the owners, with the printed page | 14 December | 45 minutes each |

## Risks watched

- **Speaking does not work well in Hindi.** We know on day 1. Then Windows listens (Win + H), or Mohit types what the owner says,
  which he writes down as a finding.
- **The laptop is slow or the internet fails during a test.** Everything is started and tried an hour before. The owner can
  tick boxes without AI.
- **More trust does harm.** It acts only on records in the app, up to the amount, and what is done is told. No money, order or
  message leaves the app.
- **Owners are polite and say that everything is good.** So we watch what they do and where they stop, and ask for the opinion
  last.
- **I write the test descriptions myself.** Three stay aside, and the real test are the three owners.

## Mohit's review, 2026-12-14 (proposals, not built in this sprint)

Speaking, listening, changing by voice and trust levels worked for him. The sample software company got **2 to 3 of 5**. Missing:

- talking to the CEO like a person, who helps to decide what to do next (the most important one);
- a room for each employee, where their work and their conversations can be seen;
- employees who team up;
- the posts of a software company: several developers with different skills, a scrum master, a manager or HR.

He decides in the [talk before sprint 9](../talks/before-sprint-9.md), part 5. The owners are now asked what they would ask the CEO.

## Out of scope for this sprint

Docker and the deploy (sprint 10); login, limits and backups for an open address (sprint 9); the whole app in Hindi;
approving by voice; an assistant that talks back; sub-companies (D62); choosing the AI on the dashboard (D57); HR (D59); new
packs; sending anything; the demo clock and tasks for people (D71).
