# How the sprints run

**For:** the coding agent. Sprints run in groups, and Mohit looks after a group, not after each sprint (D94). Each sprint still has its own
branch, commits, green CI and report.

| Group | Sprints | What it needs from Mohit at the start | Mohit looks |
| --- | --- | --- | --- |
| 1 | 9 to 13 | Chooses one of three drafts of the office. Answers the questions of all five sprints | **After 13.** Then the demo with Owner 1, Owner 2 and somebody who has never seen the app, 6 to 8 January |
| 2 | 14 and 15 | A yes to the price of the server. **Between 14 and 15:** the account, and the keys pasted into it, about 30 minutes | **After 15,** when the app is online. The first day of each owner is part of it |
| 3 | 16 to 19 | The order of the four, from what the demo and the first week online showed | **After 19** |
| 4 | 20 and 21 | What the owners miss most, and the rules of the competition | **After 21,** with the rehearsals |

## The prompt for a new chat

This is the one for group 1. The same text also works when a chat is full or has stopped: the next one finds its place.

```text
Run sprints 9 to 13 of BusinessOS for me, one after the other, as my scrum master.
Repo: C:\vscoding\Business_OS\Business_OS. The plan is on the branch sprint-09.
Follow plan/start-a-sprint.md step by step.

First look which of these sprints are already planned or finished, and go on from there.

1. Plan all of them first. Check the boards against the code and make them so exact that a smaller model can build from them.
   Make the three drafts of the office. Then ask me everything for all these sprints in one message, with your
   recommendation for each question, and stop.
2. I answer, change the model and write "go". Then build all sprints without asking me again. Each sprint gets its own
   branch, its own commits, green CI and its own report. Push everything. Do not merge into main before I say so.
3. Stop on the way only if something costs money, breaks a rule of the plan, or cannot go on without me. For everything
   else take your recommendation and write it down.
4. For each sprint you may use one helper with Opus 5.5, to check the riskiest part or when you are stuck.
5. At the end give me one short report for the whole group, a list of what I should try, everything ready for the demo,
   and the prompt for the next group.
```

For the next groups the plan is in `main`, and these parts change:

| Group | Instead of "Make the three drafts of the office" | Instead of "everything ready for the demo" |
| --- | --- | --- |
| 2: sprints 14 and 15 | Look up the real prices of the server and show them to me. Tell me when I have to paste the keys | everything ready for the first day with each owner |
| 3: sprints 16 to 19 | Look first at what the demo and the first week online have shown, and propose the order of the four | a list of what the owners should try next |
| 4: sprints 20 and 21 | List first everything that the owners reported, and read the rules of the competition | everything ready for the rehearsals |

## Which model

Mohit changes it with a click on the model's name under the text box (D95). `/usage` shows how much of the week is left.

| Work | Model | Effort | Why |
| --- | --- | --- | --- |
| Planning a group (part A) | Opus 5.5 | `max` | A mistake in the plan is built five times |
| Building (part B) and the review (part C) | Sonnet 5.5 | `medium` | Half the price of Opus for every kind of token. Exact boards and tests keep it on track |
| One helper for each sprint | Opus 5.5 | as set | Only the riskiest part, see the table below |

The model is changed once, together with the answers: after a change the new model reads the whole chat again. Every step reads the whole chat too, so the
cheapest way is a new chat with the same prompt after each finished sprint. If a chat stops at a limit, Mohit writes "continue" when the limit is back.

## First: where are we?

1. `git status`, the branches `sprint-NN`, the status on the boards, the reports, and the newest lines in `plan/decisions.md`.
2. **The questions of this group are answered there?** Then the plan stands. Do not ask again, go on in part B with the first sprint that has no
   report.
3. **Not yet?** Then begin with part A, and take over the drafts and the changed boards that are there already.
4. **The group before must be in `main`.** If it is not, stop and tell Mohit. Group 1 is different: `sprint-09` exists already, was made from
   `main`, and holds the plan.

## Part A: plan the group

**Read:** `AGENTS.md`, `plan/README.md`, `plan/conventions.md`, `plan/decisions.md`, `plan/roadmap.md`, the last report, the boards of the group, and
every file that these boards name.

1. **Check the boards** against the code, the last reports and the [backlog](backlog.md). Change what is wrong.
2. **Make them exact.** For each task: the files and functions it touches, what is saved and where, which tests prove it, and in which order. What
   several sprints share is decided once, for example the window with Aditi, which sprint 10 makes and sprint 11 uses.
3. **Drafts** for pages that are new or very different, with made-up content and outside the app. In group 1 there are three drafts of the office. Each
   also shows Home, the menu, and the places for talking to Aditi, writing down and the credits, so Mohit sees the look of all five sprints
   before they are built.
4. **Ask once.** One message with: what Mohit will have at the end, the drafts, what costs money, which rule would change, and every question of every
   board with a recommendation. "Yes to all" must be a possible answer. Commit and push the drafts and the boards before, then ask and stop.
5. **After the answers:** write them into `plan/decisions.md` and onto the boards, commit and push. Then part B.

## Part B: build one sprint after the other

For each sprint of the group, without waiting for Mohit:

1. **Branch** `sprint-NN` from the branch of the sprint before. The first one of a group comes from `main`.
2. **Compare the board with the code as it is now.** The sprint before may have changed something. Read the board, the last report and the files they name,
   not the whole plan again.
3. **Build in parts,** with tests. Run everything yourself (database, Redis in WSL, backend, frontend, worker, beat). Look first what another chat has
   left running: with two beats, planned work starts twice.
4. **Commit and push after each finished part,** only when all checks pass. The status on the board changes in the same commit. A chat can stop at a
   usage limit at any time, so nothing finished stays only on the laptop. **Group 3 (D130): commit only, do not push.** All branches are pushed at once
   after sprint 21, when everything is tested (see Part C).
5. **Play the checkpoint yourself** in the browser, on a laptop and on a phone width, and the [demo script](demo-script.md) once. Where a board says that
   Mohit or an owner tries something, play it alone and keep it for the review of the group.
6. **The helper** (Opus 5.5, at most one for each sprint) looks at the riskiest part, or helps when two tries did not solve a problem.
7. **Report:** `plan/reports/sprint-NN-report.md` with done, not done, measured, decided on the way, learned. Bring the board, the roadmap, the backlog,
   the demo script and `plan/README.md` up to date. CI must be green on the last commit.
8. **Three lines in the chat:** what is new, what did not work, what comes next. Then the next sprint.

**Stop and ask only if** it costs money; a rule below would be broken or has to change; only Mohit has what is needed (an account, a key, an owner); records
could be lost; or the checkpoint is not reached, also not with the helper. **Everything else:** take the recommendation and write it into
`plan/decisions.md`, with "Agent, sprint NN". If a sprint gets too long, "Cut first" on its board says what goes.

| Sprint | The riskiest part, for the helper |
| --- | --- |
| 9 | The conversation is put together only from saved work. Staff see no amounts, and nobody sees another company |
| 10 | Aditi can only look, never change. Every number in her answer is compared |
| 11 | Saving into stock and cash, twice pressed, and undo |
| 12 | The invitation, and what a person with a login can reach |
| 13 | Who gets into the control room. The book of credits when two workers write at the same time |
| 14 | Login and safety, the whole list; a sentence to the CEO never saves anything by itself (the people card) |
| 15 | Keys, copies that can be put back, "delete everything" |
| 16 | Without the owner's yes no sentence reaches a model (D68); a company without a post never crashes; the job card never widens tools or removes a hard limit |
| 17 | The model of each employee: the data rule (D27, D68) for every route of every level, the price before the choice, credits booked once |
| 18 | Direct talk to a top post: only marked posts, staff cannot open it, nothing "agreed" is invented; nobody gets work before the owner's yes |
| 19 | Who sees which room, staff see no amounts, nothing in the chat is invented, a message never approves |
| 20 | The parts of a payment always add up; a monthly bill is made once, also after a day off |
| 21 | The command for a fresh start never touches a real company; the push and the merge only after everything is green |

## Part C: the review of the group

1. **One page for the group,** `plan/reports/group-N-review.md`: what can be done now, each checkpoint with its result, what the agent decided on the way, what
   was left out, what the AI cost.
2. **What to try:** a list for Mohit, at most 60 minutes, with where to click and what should happen. The app runs while Mohit tries it.
3. **What belongs to the group:** for group 1 everything for the demo, see [sprint 13](sprints/sprint-13.md); for group 2 the first day of each owner, see
   [sprint 15](sprints/sprint-15.md).
4. **The prompt for the next group,** as above, with what changes for it.
5. **Write down what Mohit saw.** Repairs come before the next group. After Mohit's yes the last branch goes into `main`; it holds all the others.
   **Group 3 (D130):** Mohit's yes is given in advance. After sprint 21: all checks, migrations from an empty database, the demo played; then push
   `plan-group-3` and `sprint-16` to `sprint-21` at once; when CI on `sprint-21` is green, merge `sprint-21` into `main` and push `main`. If anything is red,
   nothing is merged: repair, test again, push again.

## Rules

**The company in the app**

- The owner talks to the CEO or another top post, not to the employees below (D43).
- The AI only reads, chooses from lists and writes sentences. Code calculates every amount and date, and decides what an employee may do
  (D31, D46, D58).
- Nothing is approved by voice (D81) or by a sentence in a chat.
- A trust level never goes up by itself; only the owner changes it (D82).
- The names of departments are fixed (D60). An AI employee only exists if it can really work (D59).
- Never show invented work or invented conversations.
- No real money, orders or messages leave the app. A change of this needs a decision by Mohit.

**The AI behind it**

- The cheapest Claude model with little thinking does the daily work; `.env` already chooses it (D56, D76). Gemini's small model is the free
  choice (`routes.json`). Build with the stand-in model, and use Claude only when a real answer is needed.
- Tell Mohit before a more expensive model is used in the app, and what it will cost. There are 25 dollars of credit (D55).
- `.env` keeps 300 calls a day for daily work (D101). Own measuring with the cheapest model may use more (D75). The limits on cost stay.
- Automated tests and CI never call a real model. Model names go in configuration, never in code.
- Billing at Google stays off. Gemini gets sample companies only. Claude gets a real company only after its owner agreed in the app (D68).

**Privacy and safety**

- The repository is public. Never commit names of the owners, recordings, transcripts, filled answer pages or `.env`.
- Never print, log or commit keys or the settings of the server. Only Mohit pastes keys into the server.
- Do not touch the databases `Business_OS` and `mentoring_db`, or the companies "Mohit kumar" and "xtream software". Use `businessos`,
  `businessos_test` and sample companies only.
- Ask Mohit before anything that costs money, and which limits the server gets.

**The plan**

- Work only on the boards of this group. New ideas go into the [backlog](backlog.md) or on a board as proposals, not into code.
- What the research and the owners say are proposals, not requirements (D16). New decisions go into `plan/decisions.md`.
- The look of the app follows the draft that Mohit chooses at the start of group 1.
- Each sprint adds its cases to the measurement, so that sprint 14 and 20 can measure everything together.
- **Nothing goes into `main` before Mohit says so.**
- Use simple words with Mohit.
