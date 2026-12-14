# Sprint 18: Employees like plugins (draft)

**Status:** draft of 2026-12-14. The goal is agreed (D92), the order of 16 to 19 and the details below are not. When sprints 16 to 19 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** should. The order of 16 to 19 is decided after the next demo. **Size:** about 50 hours. **Ready by, at the latest:** Sunday, 7 February.
**Goal:** the owner puts the team together like apps on a phone: add, replace, teach.
**Checkpoint:** one employee is taken out, another one is put in, and the open work goes on. An employee who did something wrong gets a better job
description and passes the practice run.

**Who asked for it:** Mohit: employees like plugins, and an analyst for a department or the whole company. Owner 2: "Repair the instructions when an employee
works badly." Owner 1: an employee who writes to the seller and asks for a better price.

## What you will see at the end

1. **A page with all jobs that are ready:** what they do, what they need, what their work costs in credits. One click: add.
2. **Replace:** the new one takes over the open work, and starts with asking for everything.
3. **Change the job** of somebody who works already. A new practice run follows, and one click brings the old job back.
4. **"Tell Aditi what was wrong":** she proposes what should change in the job, and you say yes or no.
5. Three new AI employees: an **analyst,** a **buyer** who writes to sellers, and a **writer for social media.**
6. Aditi says when a post is missing, and why.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S18-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 |
| S18-02 | Full stack | **The page with ready jobs,** and "Add" | Only jobs that can really work here (D59). Two employees never remind the same customer, which can happen today (tests) | 6 |
| S18-03 | Backend | **Replace** | Open work goes to the new one, nothing is done twice. More freedom is not inherited (D82) (tests) | 5 |
| S18-04 | Full stack | **Change the job** of a working employee | Work that is running ends with the old job. The new one starts after the practice run. Going back is one click (tests) | 7 |
| S18-05 | Full stack | **"Tell Aditi what was wrong"** | Her proposal only changes things that a job may contain. Nothing changes without a yes. What was wrong becomes a case in the measurement (tests) | 6 |
| S18-06 | Backend | **The analyst:** what changed, and what to look at, for one department or for all | Every number from code. "Nothing special" is a good answer too (tests) | 6 |
| S18-07 | Backend | **The buyer:** writes to sellers, and compares what they answer | The owner sends the text and pastes the answer. Code compares the prices. Nothing is ordered by it (tests) | 6 |
| S18-08 | Backend | **The writer for social media:** posts as drafts | Only from real goods and facts of the company. No invented reviews or offers. Never posts by itself (tests) | 5 |
| S18-09 | Backend | **A post is missing:** Aditi says so, with the reason from the records | At most one proposal a week, and "No" is remembered (tests) | 3 |
| S18-10 | Full stack | **Add or close a department** later | The names stay fixed (D60). People and open work move first (tests) | 3 |
| S18-11 | Review | Demo script, CI, report | CI green | 2 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **Which three jobs first?** | Analyst, buyer, social media. If Owner 1 wants it more: somebody in Production who says what to make this week, from orders, best sellers and stock |
| **Can the owner write a job freely?** | No. The owner says it in own words, and the job is put together from abilities that exist. So it stays safe |
| **Two versions of an employee side by side?** | Later. With few pieces of work a comparison says nothing |

## Builds on

`hiring_data/work.json` (three jobs today), `services/hiring.py`, `services/specs.py` (jobs have versions already), the practice run, the mark "right" or "wrong"
with a note on every task.

## Cut first

Departments, then "a post is missing", then the writer for social media.

## Not in it

Employees who form groups by themselves; a shop where others offer jobs; posting to Instagram by the app.
