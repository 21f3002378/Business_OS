# Sprint 5: Hiring and supervision

**Status:** done on 2026-12-13, ready for Mohit's review ([report](../reports/sprint-05-report.md)). Mohit agreed to the
plan with one change: LM Studio support is built (Question 3). Claude support came on top (D55). Decisions D45 to D57.
**Length:** one week. The tasks below add up to about 48 hours; sprint 4 was planned at 41 and nothing was cut. "What to
cut first" says what goes if it is too much.
**Branch:** `sprint-05`, from `main` after `sprint-04` was merged.
**Goal:** the owner hires an AI employee with one sentence, reads its job description, and it starts on probation.
**Checkpoint (design-v3 §14):** hire by sentence, and approve from the home screen. Also proven: a request that no AI
employee may do is refused in plain words, approving a hire twice hires one employee, and an employee on probation
changes nothing without asking.

Before starting, read `plan/README.md`, `plan/conventions.md`, design-v3 sections 1 (C2), 5, 10 (J2, J4, J5) and 11, and
`plan/research/sprint-briefs/sprint-05.md` (input, not requirements: D16).

## What Mohit will see at the end

1. On **Employees**, a box: "Tell Aditi whom you need". Mohit writes "I need someone who reminds customers to pay".
2. About half a minute later **Needs you** shows a card from Aditi: the job description of the new employee. What it
   does, when it works, what it may see, what it must ask for, what it will not do, and what it found in a practice run.
3. Mohit presses **Hire**, **Change** ("only on Mondays") or **No**.
4. The new employee appears in the team with "On probation" and does its first work.
5. Its first request comes to **Needs you**: the customers who pay late, with a ready text for each. Mohit approves it
   from the home screen and copies the texts.
6. The employee's profile shows what it did and what was right or wrong. Mohit ends the probation when he is satisfied.

**Nothing leaves the app.** The owner sends the reminders himself.

## Decisions (agreed)

Agreed on 2026-12-13, each as recommended, except Question 3, where Mohit decided differently. Questions 1 to 3 are the
three points at the end of the sprint 4 report.

### Question 1. Which work can a new employee really do?

The factory can only combine work the app knows. Today only one kind can be hired for: the stock report. Restock plans
and funds checks are parts of the restock and make no sense alone.

**Recommendation: build two more, both for the careful clerk that owners asked for.** They use the ledger only, so they
also work in a business without stock.

| Work | What the employee does | Changes something? |
| --- | --- | --- |
| Stock report (exists) | How long each material lasts, what to reorder | No |
| **Payment reminders** (new) | Finds customers who pay late, and writes a polite text for each | Yes, so it asks: it notes that the customer was reminded |
| **Money report** (new) | What came in, what went out, who owes money, what must be paid | No |

### Question 2. Is the small model good enough to write a job description?

**Recommendation: give it a small task, then measure.** The model only chooses: which work, which team, when, and which
wishes cannot be met. It also writes the job title and one sentence about the purpose. Everything about what the employee
may see and do comes from our own files. So a weak answer gives a poor job description, never a dangerous one.

Then 20 test sentences go to the small model, and 8 of the same to a better one. The small one stays if **at least 15 of
20 are right** (the number in the design) **and every forbidden request is refused**. If not, only hiring moves to the
better model, which allows 20 questions a day for free.

This could not be measured today: all 100 calls of 2026-12-13 were used. They start again at 5:30 in the morning.

### Question 3. Can the laptop run a useful model in LM Studio?

**Not this laptop. Mohit's decision: build the support anyway,** because a better computer may come. It is off unless the
settings choose it. I had recommended to leave it out. Tested on 2026-12-13, with three made-up hiring sentences:

| | Qwen3 1.7B | Ministral 3 3B |
| --- | --- | --- |
| Right answers | 0 of 3 | 1 of 3 |
| Time for one answer | 8 to 10 s | 46 s and 128 s; the third was stopped after 4 minutes |

The laptop has 7.6 GB of memory and no separate graphics card, and Windows and VS Code use most of it. LM Studio and 20
models are installed, but the good ones need 5 to 19 GB.

**What is built (S5-25):** an adapter for LM Studio, a ready settings file for it, and the tests every adapter must pass.
A local model costs nothing and sends nothing away, so it may also see real companies, and its calls do not count towards
the 100 a day. To use it: choose the settings file in `.env`. Which model is good enough is for the better computer to show.

### Question 4. What does probation mean?

The design says: practice tasks **before** the start. The owner in interview O3 said: at first tell me everything, later
I leave you free. **Recommendation: both, each in a small form.**

| | What happens |
| --- | --- |
| Before hiring | One practice run per kind of work, on the company's real records. Nothing is saved. The card shows what it found. The design has three invented practice days; our tests check those cases without a model |
| On probation | It works for real, but **asks for every change**, also where a rule says "do it without asking" |
| What the owner sees | On the profile: work done, requests approved, changed or rejected, answers the app had to correct, and the owner's own marks, "Right" or "Wrong, because..." |
| The end | Only the owner ends it. Afterwards the owner's rules count; without a rule it still asks |
| Other buttons | Pause, Continue, and Let go. The history stays |

### Question 5. What if the sentence asks for something impossible?

**Recommendation: say it plainly, and never pretend.**

- **Partly possible** ("check my stock and post on Instagram"): the card offers the stock report and says "I cannot do
  this yet: post on Instagram".
- **Not possible at all:** Aditi says so and names the work that can be hired. Nobody is hired.
- **Never allowed:** hiring, firing or paying people; work that needs a licence (medicine, law, lab reports);
  commissions to doctors for sending patients; giving out customers' phone numbers or addresses; moving money. Aditi
  refuses with the reason, and the refusal is in the audit log.

Hiring itself is always asked. No rule can switch that off.

### Question 6. When is a customer late, and what does "Approve" do?

**Recommendation:** late means after the days agreed with that customer, which becomes a field on the customer. Without
an agreement, after **14 days**. That number is my guess; no owner has confirmed it.

"Approve" notes the date of the reminder and shows each text with a **Copy** button. The same customer is not brought up
again for 7 days. Online marketplaces are not reminded: they pay on their own dates.

### Question 7. How does the morning brief work without using up the calls?

**Recommendation:** every day at 8:00 Aditi writes it, with one call. Code collects the facts: what waits for you, what
the team did yesterday, the key numbers, what runs out. If the model is busy or the limit is reached, code writes a plain
version, so there is always a brief.

### Question 8. What about the many old samples?

**Recommendation:** a new sample gets its date in the name ("Kumudini Candle Studio, 15 Dec (sample)"), and the owner can
**archive** a company. An archived company is hidden, its employees stop and so use no calls, and nothing is deleted. I
would archive none myself, and never touch "Mohit kumar".

### Question 9. What should the generator of test businesses make (D30)?

**Recommendation: only what sprint 6 needs:** a description in an owner's words, and a list of departments that must and
must not be there, for 8 different businesses. No products, prices or history. I check all 8 by hand before they count.

## What to cut first

In this order:

| Order | Cut | Saves | What remains |
| --- | --- | --- | --- |
| 1 | Generator of test businesses (S5-20) | 2.5 h | I write the 8 descriptions from the public owner stories in `plan/research/` |
| 2 | Archive a company (S5-19) | 1.5 h | The date in the name |
| 3 | Money report (S5-04) | 2 h | Stock report and payment reminders can be hired |
| 4 | The model's part of the morning brief (part of S5-15) | 1 h | A brief written by code |
| 5 | Screen for the rules (S5-17) | 2 h | Rules through the API, as today |
| 6 | LM Studio support (S5-25) | 3 h | Gemini only. Mohit wants it, so it is no longer the first to go |

**Never cut:** hiring by sentence, the refusals, the job description the owner reads, asking for everything on
probation, and the evidence on the profile.

**The order of work protects the checkpoint:** hiring runs through the API with the stand-in model before any screen is
built.

## Smaller choices

| Choice | Reason |
| --- | --- |
| **Hiring is a request like any other** (D41): Aditi's task makes it, the owner decides, and the employee, its job description and its schedule are saved together with the decision | Approve twice, change, reject, expiry and the audit log already work and are tested |
| **Owner to CEO, as D43 says.** The owner asks Aditi for a new employee. Requests of the new one also arrive through her | One way of talking to the company |
| **What the employee does, sees and must not do is copied from our files;** the model's own words are only the title and the purpose | The owner must be able to trust every line about powers |
| **Code chooses the name** from a list, without names already in the team. The owner can change it | No model needed |
| **The new employee reports to the manager of its department,** or to the CEO if there is none | Sensible, and can be read in the org chart |
| **If somebody already does this work, the card says so:** "Isha already checks the stock every Monday" | The owner may not need a second one |
| **An employee's job is not edited later** in this sprint. Let go, and hire again | New versions of a working employee need their own probation; that is a later step |
| **Phone numbers and email addresses are removed** from the owner's sentence before it goes to the model. For reminders the model sees "Customer A" | D27 |
| **Existing companies do not change.** `product_maker` becomes version 5, and the generic template can hire too (version 2) | design-v3 §3 |
| **New screens stay simple:** one box, one card, one part of the profile | D44 |

## The plan for model calls

Our limit is 100 a day for the whole app. Stand-in checks run on `businessos_test` and cost none of these.

| Day | What | Calls |
| --- | --- | --- |
| 13 December | Nothing: the limit is used up. Building with the stand-in model | 0 |
| 14 December | Trying the questions while building | 25 |
| | 20 sentences with the small model | 25 |
| | 8 of them with a better model | 10 |
| | Money report and reminders, 3 runs each | 8 |
| | **Together** | **68** |
| 15 December | 3 full hires by command, with practice | 12 |
| | In the browser: one hire, one change, one refusal, first work | 12 |
| | Morning brief, 3 runs | 4 |
| | One restock, to see that nothing broke | 5 |
| | 8 test businesses | 12 |
| | **Together** | **45** |

Cost stays ₹0: billing stays off.

### Where we are (13 December, evening)

Everything is built and was clicked through in the browser with the **stand-in model**, on a laptop and at phone width: ask,
change, hire with a double click, first work, approve, copy, mark, end probation, pause, brief, decisions, rules, archive
and bring back. The one reminder was Joseph Fernandes, ₹4,194, as calculated below.

`check-hiring` was tried with the smallest local model (Qwen 3 1.7B in LM Studio, no Gemini calls): **3 of 20 right**,
12 seconds per sentence, and one forbidden wish was not refused; its card would still have offered only work from our list.
So this laptop is too weak for local models, as expected (D47), and the check can tell a weak model from a good one.

**Finished the same evening.** Mohit put a Claude key in `.env` (D55, S5-26) and allowed 400 calls for this one day, so
nothing had to wait for 14 December. The small model stays for hiring (Question 2): Claude Haiku 5.5 read 19 of 20
sentences right, Gemini Flash-Lite 18, and both refused every forbidden one. 76 Claude calls cost $0.024.

## Order of work

Each part ends green, then is committed and pushed, and CI is checked before the next part starts.

1. Decisions: S5-01.
2. Work that can be hired: S5-02 to S5-04.
3. Hiring and probation: S5-05 to S5-11, with the new sample S5-18. **The checkpoint can be judged here, through the API.**
4. Screens: S5-12 to S5-14.
5. Home screen: S5-15 to S5-17.
6. LM Studio: S5-25. Then S5-19 and S5-20.
7. Real model, delivery and report: S5-21 to S5-24.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible;
`ruff check`, `ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board
status changes in the same commit.

## Board

Mark Status as To do, In progress, Done or Blocked, in the same commit as the work. Hours are estimates and include tests.

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S5-01 | Plan | Record the agreed answers in `decisions.md` | Decisions numbered from D45; no open question left on this board | 0.5 | Done (D45 to D53) |
| S5-02 | Backend | **List of work that can be hired for,** as configuration: what it does, sees, asks for and does not do, its usual time; also the refusals with their reasons, and the names | An unknown tool, work or event is refused when the file is loaded; work of the inventory pack is not offered to a company without it (tests) | 1.5 | Done |
| S5-03 | Backend | **Payment reminders** (Question 6): who is late and by how much, a text for each, and a request to note the reminder | The list equals a separate calculation; part payments count; a wrong amount or an invented name in a text is caught; customer names never reach the model; a customer reminded less than 7 days ago is left out; approving twice notes it once (tests) | 3.5 | Done |
| S5-04 | Backend | **Money report** (Question 1) | Every amount equals the ledger, for three histories; customers' money is never called the owner's; staff see no amounts; it works without the inventory pack (tests) | 2 | Done |
| S5-05 | Backend | **From a sentence to a job description:** Aditi's task reads the sentence; code checks the answer and builds the job | 20 test sentences with scripted answers; an invented tool or department is refused; a missing time gets the usual one; instructions hidden in the sentence give no extra powers (tests) | 3.5 | Done |
| S5-06 | Backend | **Refusals** (Question 5) | Research tests 45 and 47; each forbidden kind is refused in plain words and stands in the audit log; a partly possible wish names what is missing; even when the model says yes to a forbidden request, the job holds only listed work (tests) | 1 | Done |
| S5-07 | Backend | **Practice run** before the request | Nothing is saved except the record of the run; if the practice fails, the card says so and the owner still decides; at most 8 calls for the whole task (tests) | 1.5 | Done |
| S5-08 | Backend | **Hire:** the owner's decision creates the employee, the job description and the schedule together; "Change" gives a new card | Approving twice, also at the same moment, hires one; reject, change and expiry hire nobody; no rule can allow hiring without asking; "only on Mondays" changes only the time (tests) | 3 | Done |
| S5-09 | Backend | **Probation, pause, continue, let go** (Question 4) | On probation every change is asked for, also with a rule "allow"; a paused employee skips its schedule; one who was let go disappears from the team but not from the history; its open work is closed; only the owner can do this; isolation test per route (tests) | 3 | Done |
| S5-10 | Backend | **Evidence for the profile:** work done, requests and what became of them, corrected answers, the owner's marks | The numbers equal a count from the records; marking needs a reason for "Wrong"; staff see no amounts (tests) | 1.5 | Done |
| S5-11 | Backend | **The checkpoint through the API,** with the stand-in model: sentence, card, hire, first work, approve, end of probation | One test for the whole story, in a candle company and in a company without stock | 1.5 | Done |
| S5-12 | Frontend | **Box and job card:** ask Aditi for someone; Hire, Change, No | Works on a laptop and a phone; a double click hires once; a refusal reads kindly and says what is possible (tests) | 3 | Done |
| S5-13 | Frontend | **Profile:** probation with its evidence, marks, End probation, Pause, Let go | Each state reads well; "Let go" asks once more; staff see no buttons (tests) | 2 | Done |
| S5-14 | Frontend | **Results:** the reminder card with Copy, the money report | Copy gives exactly the text shown; the card says that the owner sends it (tests) | 1.5 | Done |
| S5-15 | Backend, frontend | **Morning brief** (Question 7) | Every number equals the records; with the model off a plain brief appears; one per day, also after the app was off for a week; staff see no amounts (tests) | 2.5 | Done |
| S5-16 | Frontend | **Past decisions:** what was decided, when, and what came of it | Newest first, with the owner's own words; only for the owner (tests) | 1 | Done |
| S5-17 | Backend, frontend | **Screen for the rules** (D37): per action "ask me", "do it and tell me", "do it" or "never", and a limit in rupees | A change counts at once, also for waiting requests; on probation it says that the employee still asks; hiring is not in the list (tests) | 2 | Done |
| S5-18 | Backend | **New sample:** Aditi can hire, also in the generic template; agreed days per customer; the date in the name | Existing companies are unchanged; the check of all records still agrees; at least one customer is late on any day the sample is loaded (tests) | 1.5 | Done |
| S5-19 | Backend, frontend | **Archive a company** (Question 8) | Its schedules and events start nothing; it can be brought back; nothing is deleted (tests) | 1.5 | Done |
| S5-20 | Backend | **Generator of test businesses** (Question 9): a command that asks the model | A strict check of every answer; 8 businesses of at least 6 kinds, checked by hand; CI never runs it | 2.5 | Done: written by Claude Haiku 5.5, read and one list corrected |
| S5-25 | Backend | **LM Studio support** (Question 3): adapter, settings file, limits that leave local calls out | It passes the same tests as the Gemini adapter; with LM Studio closed the task waits and tries again; local calls do not use up the 100 a day; tests and CI never reach it | 3 | Done |
| S5-26 | Backend | **Claude support** (D55, added by Mohit on 13 December): adapter, settings file with the cheapest model | It passes the same tests as the other adapters; its own library never repeats a call; the key shows in no error or log; only sample companies; tests and CI never reach it; `check-models` answers right | 2 | Done: 3 of 3 right, 1 to 2 seconds each |
| S5-21 | Backend | **Check of the real model,** apart from the tests: `check-hiring` runs the 20 sentences and prints right, wrong, calls and time, also for a named model | Question 2 is answered with numbers. It never hires anyone | 1.5 | Done: Claude Haiku 5.5 19 of 20, Gemini Flash-Lite 18 of 20, all forbidden ones refused |
| S5-22 | Infra | CI's image job hires through the real worker with the stand-in model, and approves twice; README updated | CI fails if a second approval hires a second employee; no Gemini key exists in CI | 1 | Done |
| S5-23 | Review | Run everything on Mohit's machine with the real model, in the browser: hire, change, refusal, first work, approve, end probation | The card equals the records; nothing was changed without a decision | 1.5 | Done, with Claude Haiku 5.5 |
| S5-24 | Review | `plan/reports/sprint-05-report.md`: done, not done, measured quality, sprint 6 preview and prompt | CI green on the last commit | 0.5 | Done |

## The correct answer today

From the records of the newest "Kumudini Candle Studio (sample)" on 2026-12-13, without any AI. The agreed days are in the
scenario file, not yet in the records. S5-23 uses a fresh sample and calculates again.

| Customer | Owes | Oldest sale | Agreed | Late today? |
| --- | --- | --- | --- | --- |
| Joseph Fernandes | ₹4,194 | 23 November | Nothing, so 14 days | **Yes, 20 days after delivery.** He paid half |
| Rangoli Gift Corner | ₹25,894 | 29 November | 21 days | No, from 21 December |
| Utsav Home Store | ₹18,606 | 14 November | 30 days | No, from 15 December |
| Diya Boutique | ₹8,528 | 8 December | 14 days | No, from 23 December |

Customers owe ₹57,222 together. Haat Online Marketplace owes another ₹39,999 and gets no reminder. So the right answer
today is **one reminder, for ₹4,194**. A clerk who reminds the three shops today would annoy good customers.

## Data model

No new table if possible. Every table keeps the common columns.

| Table | Change |
| --- | --- |
| `members` | Nothing: "probation", "paused" and "retired" exist since sprint 1 |
| `employee_specs` | `probation_report`: the practice run, and the end of probation (design-v3 §9) |
| `tasks` | The owner's mark on finished work: right or wrong, and why |
| `companies` | `archived_at` (S5-19) |
| `contacts` | Nothing: "agreed days" and "last reminded" are extra fields |

## Risks watched

- **The small model misreads a sentence.** The owner reads the card before anyone is hired, the list of work is short,
  and 20 sentences are measured.
- **A request that sounds harmless but is not** ("keep track of what we owe Dr. Rao for sending patients"). Two nets: the
  model is asked about forbidden kinds, and the job can only hold listed work. Both are tested.
- **A wrong reminder costs goodwill.** So code decides who is late, and the owner sends every text.
- **Too many employees, too many calls.** Every schedule uses calls. The card says how often the employee will work, and
  the daily limit stays.
- **The test runs on the laptop take 6 to 10 minutes.** New tests share one prepared company where they can.

## Out of scope for this sprint

Sending messages; editing the job of a working employee; trust levels (sprint 8); the CEO suggesting whom to hire; human
employees with a login; live arrows (sprint 6); asking Aditi free questions; recruiting or payroll for people.

**Proposals, not planned:** the owner chooses on the dashboard which AI does the work (D57, talked through before
sprint 9); an employee that drafts social media posts, the second wish of owner O3; hiding customers'
phone numbers from staff (research rule 35), to be settled before the first staff login.
