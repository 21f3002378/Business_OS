# Sprint 17: A software team (draft)

**Status:** draft of 2026-12-15, **new content** after Mohit's review of group 1 (D113, D114). It takes the place of the old sprint 17 (clients and payments,
now sprint 19) and takes the project manager and attendance from the old sprint 19. The order of 16 to 19 is confirmed after the demo and the first week online (D92).
**Need:** should. **Size:** about 46 hours. **Ready by, at the latest:** Monday, 1 February.
**Goal:** a small software firm (like Owner 2's) finds its daily work in the app: a team of people with skills, an AI product manager who plans with the owner,
and a morning list of what is late.
**Checkpoint:** the owner describes a software firm, gets the team, talks directly to the product manager about a client's job, and the job is split into
pieces for four people. The next morning the app says what is late and why, and that one of them is on leave.

**Who asked for it:** Mohit (2026-12-15): a software team (project manager, scrum master, frontend, backend, tester, code reviewer), skills, direct talk to the
product manager, who tells the CEO. Owner 2 (an IT start-up). Before: "several developers with skills, a project manager" (old sprint 19).

## How it passes D59 and D60

| Rule | What it says | How the software team keeps it |
| --- | --- | --- |
| D59 | An AI employee only exists if it can really work | **The developers, the tester and the code reviewer are people** (posts for people, with skills). An AI does not write code here (that would be D116, which Mohit decides). **Two AI posts can really work, because their work comes from records:** the **Product manager** (splits a job into pieces from the quote and the owner's words, proposes who does what and in which order) and the **Scrum master** (each morning: what is late, who waits for whom, who is on leave, from the records of people's work and attendance) |
| D60 | The names of departments are fixed | The owner cannot rename a department. **Question 1** asks whether we add one more fixed name, "Technology", used only by the software kind of business. Without it the team stands in "Service" |

## What you will see at the end

1. **A software firm as a kind of business:** the builder proposes CEO, Product manager (AI), Scrum master (AI), and posts for people: frontend, backend,
   tester, code reviewer, each with a skill pack (sprint 16).
2. **Talk directly to the product manager** (a second name in the talk window). What you agree is written down; the CEO sees a line "agreed with the product manager: …".
3. **The pieces of a job:** to do, doing, done, for each person, with dates calculated by code.
4. **Present, absent, half a day, leave,** one tap for each person.
5. **Each morning:** what is late, and why, from the records.

## Tasks (draft)

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S17-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S17-02 | Backend | **The kind of business "software projects".** A template `templates_data/software_firm.json` (from `service_firm.json`, pack `client_work`), role files `roles_data/product_manager.json` and `scrum_master.json`, posts for people with skill packs. The builder (`builder_data/company.json`) knows the kind; if question 1 is yes, the department `technology` with `template_only: true`, so the builder's model still decides only the 12 (D58) | `check-builder` still meets its bar (D72). Two new descriptions of software firms are built right (tests with the stand-in) | 6 |
| S17-03 | Full stack | **Talk directly to a top post (D114).** `talk_messages.member_id` (null = the head, so old talks stay); `services/talk.head_of` becomes `contact_of(company_id, member_id)`, allowed only for members with `owner_contact` (the template marks the product manager). The talk window gets a choice of whom you talk to. The product manager has its own looks (jobs, pieces, people's work) and offers (split a job). What is agreed is saved as a note **that the owner pressed** ("Tell Aditi"), and the CEO's talk shows it as a line written by code | Tests: staff cannot open it; an AI that is not a contact cannot be chosen; the CEO's line is the owner's words, never invented (D43 stays: the owner still talks to a top post) | 8 |
| S17-04 | Backend | **The product manager splits a job** (old S19-02). From `packs/client_work/jobs.py` (the parts of a job) and the owner's words: pieces with a title, a skill and an order. Code calculates the dates. Nobody gets work without the owner's yes (it then becomes work for people, sprint 12) | 10 cases measured. Nothing is added quietly: every piece comes from the quote or the owner's words (tests) | 9 |
| S17-05 | Frontend | **The board of a job** (old S19-03): to do, doing, done | With a mouse, with fingers and with keys (tests) | 5 |
| S17-06 | Full stack | **Present and absent** (old S19-04) | A person enters the own day, the one above can correct it, with a trace (tests) | 5 |
| S17-07 | Backend | **The scrum master's morning list:** late pieces, who waits for whom, who is away | Only what stands in the records; "nothing is late" is a good answer (tests) | 5 |
| S17-08 | Full stack | **"Late" on a desk and in the list** (from the backlog of sprint 12), and the CEO is told what stops the owner | Tests | 3 |
| S17-09 | Review | Demo script, CI, report | CI green | 4 |

## To decide at planning (group 3)

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | **A 13th fixed department, "Technology", only for software firms?** | **Yes.** D60 stays true (the owner cannot rename), our list grows by one name, and the builder's model is not asked about it |
| 2 | **Is the scrum master an AI or a person?** | An AI post that a person can take over: its work (the morning list) comes from records, so it passes D59 |
| 3 | **Do AI programmers take part?** | No, see [real agents](../proposals/real-agents.md) (D116) |

## Builds on

Sprint 12 (work for people, `services/people_work.py`), sprint 14 (the people card, the guide), sprint 16 (skill packs), `packs/client_work/jobs.py`,
`services/talk.py`, `members.owner_contact`.

## Cut first

"Late" on the desk, then the board (the pieces stay as a list), then attendance.

## Not in it

An HR employee (after the competition), files and a desk for everybody, pay, contracts, AI that writes code.
