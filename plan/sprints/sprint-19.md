# Sprint 19: Projects, HR and the desk (draft)

**Status:** draft of 2026-12-14. The goal is agreed (D92), the order of 16 to 19 and the details below are not. When sprints 16 to 19 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** could. **This is the first sprint to leave out** if time gets short. **Size:** about 42 hours. **Ready by, at the latest:** Saturday, 13 February.
**Goal:** a software firm and a workshop with helpers find their daily work in the app.
**Checkpoint:** a job for a client is split for four people. The next day the app says what is late and why, and that one of them is on leave.

**Who asked for it:** Mohit: several developers with skills, a project manager, HR, and a desk with a folder for everybody. Owner 2: "HR checks all employees, also
people." Owner 1: attendance, and helpers who need every step explained.

## What you will see at the end

1. **An AI project manager** who splits a job into pieces, proposes who does what and in which order, and says each morning what is late.
2. **A board for each job:** to do, doing, done.
3. **Present, absent, half a day, leave,** with one tap for each person.
4. **An AI employee for HR:** who is away, whose work must move, the list at the end of the month.
5. **Steps for a piece of work,** written once, followed on the phone.
6. **A desk for everybody:** files and notes, with a limit.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S19-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 |
| S19-02 | Backend | **The project manager** | The pieces come from the quote and the words of the owner, nothing is added quietly. Dates are calculated by code. Nobody gets work without a yes. 10 cases measured | 10 |
| S19-03 | Frontend | **The board for a job** | With a mouse, with fingers and with keys (tests) | 5 |
| S19-04 | Full stack | **Present and absent** | A person enters the own day, the one above can correct it, with a trace (tests) | 5 |
| S19-05 | Backend | **HR** | Never decides about hiring, pay or letting somebody go (research rule 17). Says only what stands in the records (tests) | 5 |
| S19-06 | Full stack | **Steps for helpers** | The AI proposes them from a few words, a person corrects them. "Done" for each step (tests) | 4 |
| S19-07 | Full stack | **The desk:** files and notes | A limit for each company, a setting. Only known kinds of files. Nobody outside the company can open one (tests) | 7 |
| S19-08 | Full stack | **What everybody should know:** one page about the company that all AI employees read | The owner writes it, or says yes to a proposal. Each line can be taken away (tests) | 3 |
| S19-09 | Review | Demo script, CI, report | CI green | 2 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **How large is a desk?** Mohit said 1 GB | Start with 50 MB for a company, as a setting. Our texts are tiny, and storage on a server costs money every month |
| **Do AI employees read the files?** | Not yet. First people use them. Reading files is a door for tricky texts and needs its own tests |
| **Do AI programmers take part?** | No. People write the software, the app keeps the job together |

## Builds on

Work for people (sprint 12), the parts of a job (`packs/client_work/jobs.py`), and pictures from sprint 16.

## Cut first

The desk, then the board, then HR (attendance stays).

## Not in it

Pay for people; contracts; tracking of working time by the minute; files from other services.
