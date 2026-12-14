# How to start a sprint

**For:** the coding agent. Mohit starts a sprint in a new chat with this text and changes only the number:

```text
Start sprint 10 of BusinessOS. Work like a scrum master, as you did in the sprints before.
Repo: C:\vscoding\Business_OS\Business_OS
Follow plan/start-a-sprint.md step by step.
```

## Read first

`AGENTS.md`, `plan/README.md`, `plan/conventions.md`, `plan/decisions.md`, `plan/roadmap.md`, the report of the sprint before, the draft
board `plan/sprints/sprint-NN.md` and every file that this board names.

## Steps

1. **Branch.** Check that the branch of the sprint before is merged into `main`. If it is not, stop and tell Mohit. If `sprint-NN` exists
   already, go on there. If not, make it from `main`.
2. **Check the draft of the board.** Compare it with the code and with what the sprints before have taught. Change what is wrong.
   Look through [backlog.md](backlog.md) for wishes that fit.
3. **Ask.** Show Mohit the goal, the checkpoint, what will be visible at the end, what to cut first, and the questions with a recommendation
   for each. Wait for a yes. Then write the answers into `plan/decisions.md`.
4. **Build in parts,** with tests. Run everything yourself (database, Redis in WSL, backend, frontend, worker, beat) and check it in the
   browser, on a laptop and on a phone width. Look first what another chat has left running: with two beats, planned work starts twice.
5. **Commit and push after each finished part,** only when all checks pass, and look whether CI is green. The status on the board changes in
   the same commit. **Do not merge into `main` before Mohit says so.**
6. **Let Mohit try it.** A short list of what to do and where to look, at most 45 minutes. Write down what Mohit saw.
7. **Report.** Write `plan/reports/sprint-NN-report.md`: done, not done, measured, what Mohit saw, what was learned, preview of the next sprint.
   Bring the board, the roadmap, the backlog and `plan/README.md` up to date. Tell Mohit what to review.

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
- Tell Mohit before a more expensive model is used, and what it will cost. There are 25 dollars of credit (D55).
- `.env` keeps 100 calls a day for daily work. Own measuring with the cheapest model may use more (D75). The limits on cost stay.
- Automated tests and CI never call a real model. Model names go in configuration, never in code.
- Billing at Google stays off. Gemini gets sample companies only. Claude gets a real company only after its owner agreed in the app (D68).

**Privacy and safety**

- The repository is public. Never commit names of the owners, recordings, transcripts, filled answer pages or `.env`.
- Never print, log or commit keys or the settings of the server. Only Mohit pastes keys into the server.
- Do not touch the databases `Business_OS` and `mentoring_db`, or the companies "Mohit kumar" and "xtream software". Use `businessos`,
  `businessos_test` and sample companies only.
- Ask Mohit before anything that costs money, and which limits the server gets.

**The plan**

- Work only on the board of this sprint. New ideas go into the [backlog](backlog.md) or on the board as proposals, not into code.
- What the research and the owners say are proposals, not requirements (D16). New decisions go into `plan/decisions.md`.
- The look of the app follows the draft that Mohit chooses in sprint 9. Show a simple draft before a page that is new or very different.
- Each sprint adds its cases to the measurement, so that sprint 14 and 20 can measure everything together.
- Use simple words with Mohit.
