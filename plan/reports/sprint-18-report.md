# Sprint 18 report: A software team

Built on branch `sprint-18` (from `sprint-17`; local commits, pushed with the whole group, D130).

## Done

| Task | What | Where |
|---|---|---|
| S18-02 | A new line of business **"You build software for clients"** (the tick). With it the team gets a Product manager and a Scrum master (AI) and four posts for people; without it nothing changes. A template "Software firm". | `builder_data/company.json`, `templates_data/software_firm.json`, `services/builder.py` |
| S18-03 | **Posts for people only** (frontend and backend developer, tester, code reviewer): no AI job, an AI cannot take them (422 `post_person_only`); the builder starts them as "Not now". | `building_blocks.py` (`person_only`), `services/posts.py`, `TeamView.vue`, `ProposalForm.vue` |
| S18-04 | **Talk to a top post.** `talk_messages.member_id` (empty = the head, so older talks stay). A list "Talk to" when there is more than one; **Tell Aditi** copies a line word for word into the CEO's talk (audit `talk.told_head`). | `services/talk.py`, `api/talk.py`, `TalkWindow.vue`, migration `192fa85c746b` |
| S18-05 | **The product manager splits a job.** `cw_job_pieces`; dates (working days, no Sunday), people (skill words, less open work first) and the pieces are made by code; a model only proposes, and a piece without a quote line or the owner's own words is dropped. Nobody gets work before **Yes, give the work**. Without AI the owner writes the pieces. `flask check-splits` with ten cases, also in `check-all`. | `packs/client_work/pieces.py`, `splitting.py`, `evals/job_splits.json`, migration `df0a42a5392c` |
| S18-06 | **The board of a job**: the plan, and then four columns that follow the steps of people's work. | `components/clients/JobBoard.vue` |
| S18-07 | **Present and absent**: a person sets their own day (today and 7 days back); the one above and the owner correct it, and the history has before and after. | `services/attendance.py`, `AttendanceToday.vue`, migration `41219f3fe404` |
| S18-08 | **The scrum master's morning list**, written by code from the records; "Nothing is late today." No model. | `packs/client_work/morning_list.py` |
| S18-09 | **Late** in My work and in the board; Home tells the owner about late work; the CEO's brief and talk get the owner's own words about what stops them. The office drawing is not changed (D128). | `people_work.py` (`due_on`), `looks.py`, `workforce/brief.py`, `workforce/talk.py` |
| S18-10 | **"This was wrong"**: the CEO proposes at most three changes of a job card from a closed list; code drops one that breaks a rule; the owner sees before and after and presses Yes or No. Without the AI's agreement no model is asked and the job card editor opens. | `services/job_feedback.py`, `workforce/job_feedback.py`, `JobFeedback.vue`, `JobProposal.vue` |
| S18-11 | What sprints 16 and 17 left open: the post-missing message with a link, the post named in "nobody can do this", what-next names the missing post, Aditi's help names only the company's questions, the credits and data-rule tests, the control room's day in the right time zone. | see the commit |

## Differences from the plan

- **S18-10:** the proposal is a piece of work of the CEO with its own Yes and No buttons (in the task drawer), not a row in the approvals list. The rule is the same: nothing changes without the owner's button, and a sentence never approves.
- **S18-04:** the product manager's own looks are the same as the CEO's (jobs, pieces, attendance come through the look "Looks at the work of the jobs"); its talk offers "Split a job".

## What it costs

Nothing in tests (stand-in models). `pm.split_job` and `org.job_feedback` cost 2 credits each, the morning list nothing. The real measurement of the ten job splits waits for Mohit's "measure".

## Checks

See the commit of the group's last sprint.
