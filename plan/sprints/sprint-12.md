# Sprint 12: A better start, and real people (draft)

**Status:** draft of 2026-12-14. The goal and the place in the plan are agreed (D92), the details below are not. When sprints 9 to 13 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** must. **Size:** about 50 hours. **Ready by, at the latest:** Thursday, 31 December.
**Goal:** the company in the app looks like the real one from the first day, and its people can work in it.
**Checkpoint:** a firm of seven friends is set up in under ten minutes, each with the right job and the right boss. Two of them log in on a phone
(or a phone-wide window), get a piece of work and hand it in. One is sent back, with a reason.

**Who asked for it:** Owner 2, who could not give seven friends their jobs, and whose people cannot get work. Owner 1, whose chart showed posts
that nobody fills. Mohit, who wants better questions at the start and developers with skills.

## What you will see at the end

1. **Better questions** after the own words: cards to tap, two on a page, always with "Not sure" and "Skip". The list stands in
   [other apps](../research/other-apps.md), part 1.
2. **"I have not started yet"** leads to a list of first steps, not to a company that pretends to run.
3. **People with their job,** in the right department and under the right boss. This can be changed at any time.
4. **A link to invite somebody.** They choose their own password. They see no amounts and no phone numbers of customers.
5. **Give work to a person:** what, until when. They do it on a page **"My work"**, hand in a link or a note, and it is accepted or sent back.
6. After a client says yes, **Aditi proposes who does which part.** The owner confirms.
7. **"You do this now"** on posts that nobody fills yet.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S12-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 |
| S12-02 | Full stack | **The new questions** | They stand in a file. Every answer changes something in the proposal (a test for each). What the text says is not asked again. Ten descriptions are measured, and the old bar for the Builder still holds | 8 |
| S12-03 | Full stack | **First steps** for somebody who has not started, and for every new company | Customers, price, what is needed, what stops you. Each step leads to a page, and is marked as done by itself | 5 |
| S12-04 | Full stack | **People:** department, job, skills, who reports to whom | A finance person can belong to Rohan. Nobody can report to themselves, also not in a circle (tests) | 6 |
| S12-05 | Full stack | **A login for staff** by invitation | The link works once and for 7 days. The owner can take the login away. A test looks at every page and every route: no amounts, no phone numbers of customers (research rule 35) | 6 |
| S12-06 | Backend | **Work for people:** given, started, handed in, accepted, sent back, late | Every step is in the history. Work for a person never goes to an AI by mistake; isolation test (tests) | 7 |
| S12-07 | Frontend | **The same work in the office:** people at their desks, what they do, what is late | The app only shows what a person has said, and says so | 4 |
| S12-08 | Frontend | **"My work"** on the phone | Today first. Done in two taps (tests) | 4 |
| S12-09 | Full stack | **Aditi proposes who does which part** of a job, by department, job and skills | The owner confirms or changes. Nobody gets work without that | 4 |
| S12-10 | Frontend | **"You do this now"** on posts without anybody | Also in companies that exist already | 2 |
| S12-11 | Backend | The text of a job does not stop in the middle of a word any more | Test | 1 |
| S12-12 | Review | Demo script, CI, report | CI green | 2 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **The six questions** in [other apps](../research/other-apps.md) | Take them. Then look at each with Mohit for five minutes: would Owner 1 understand it? |
| **Who may accept work?** | The person above, and always the owner |
| **May a person be the boss of an AI employee?** | Yes on paper, but money and approvals still go to the owner only |
| **What does a person see of the others?** | The office without amounts, and their own work |

## Builds on

`builder_data/company.json` (departments, questions, limits), `services/builder.py`, the role `staff` in `memberships`, `@company_access`,
`services/tasks.py`. Tasks already have a due date and a place for a project.

## Cut first

"You do this now", then the proposal of Aditi (the owner gives the work alone), then skills.

## After it

Sprint 13, and then the next demo with both owners and somebody who has not started yet. Mohit looks for that third person now.

## Not in it

Attendance and leave, steps for helpers, the project manager (all sprint 19); e-mails from the app; a chat between people.
