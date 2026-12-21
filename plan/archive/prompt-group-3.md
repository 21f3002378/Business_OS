# Prompt for the next chat: plan all remaining sprints

**For:** Mohit. Paste the text below into a new chat. Change the model to **Opus 5.5 with max effort** first (planning), and to **Sonnet 5.5 medium** afterwards (building), as agreed in D94.
This was written on 2026-12-15 after Mohit started again as a new owner (an IT service) and tried the app.

```text
You are my scrum master and planner for BusinessOS. Repo: C:\vscoding\Business_OS\Business_OS. Sprints 1 to 15 are built (14 and 15 on the
branches sprint-14 and sprint-15; nothing of them is in main yet). Read in this order: AGENTS.md, plan/README.md, plan/conventions.md,
plan/decisions.md (all, especially D43, D58 to D63, D68, D81, D94, D105, D110 to D129), plan/roadmap.md, plan/backlog.md, plan/reports/group-2-review.md,
plan/proposals/real-agents.md, and the boards plan/sprints/sprint-16.md to sprint-21.md. Use simple words with me.

YOUR TASK: plan ALL remaining sprints again, 16 to 21, in one go, so exact that a smaller model (Sonnet 5.5 medium) can build from the boards.
Check every task against the real code, as before (file names, functions, tables, tests). Do NOT build anything in this chat.

LEAVE OUT (keep them parked in the backlog, do not plan them):
- the deployment: server, accounts, keys, UptimeRobot, nightly copy on a server, the first day with owners (S15-02, S15-03 server part, S15-04 UptimeRobot, S15-11);
- everything that needs my own hands, my money or the real owners: the demo of 6 to 8 January, the repairs after it (S14-14), real phones (S15-10),
  the clean `flask check-all` run (I say "measure" myself), the competition (no rules, D108, do not ask).
Do not create accounts, accept prices or order anything.

WHAT I SAW as a new owner (plan/decisions.md D124 to D128, use them as the first part of the new plan):
1. Only the CEO must exist. Sales manager, finance manager, a tech expert and every other post should be plug-ins that I choose when the company is
   made, and add or remove later. If a post is already filled by a person in my business, I mark it as a person instead of an AI. The CEO leads
   all of them, AI and people. Work that needs a missing post must not break: the CEO says "nobody does this yet, add a ...".
   Plan this as the new first part of sprint 16 (it changes the start of a company: templates in start_data / the creation flow, the office,
   what the CEO offers, the engine's work that expects a post). Check what in the engine and tests assumes the three fixed employees.
2. The job card (what I do / what I may do / what I do not do) must be editable by the owner: his own duties, changed words, lines removed, with one
   click back and the audit log. Keep the safe form of D125: hard limits and tools stay in code; the AI only reads, chooses and writes.
3. The ready questions of "Ask Aditi" must be what a real owner of that kind of business asks ("what sells best" is wrong for a service business).
   Take them from the template of the kind of business and from plan/research/, and plan how we test them with the owners.
4. A FAULT to plan first (D127): in a real company the AI answers "not allowed to read this company" and stops, also for "hire a person in marketing".
   It is the agreement of D68, not a limit. Plan the fix: a plain answer with a button to allow it, the question asked once when the company is made,
   and sentences that need only the owner's own words must still work (ready buttons or an allowed cheap route). Name every place that can end in this wall.
5. The office layout is 10 of 10: do not change it.

THEN take the existing drafts (sprint 16: model level, skill packs, replace, change the job; 17: a software team; 18: the company chat and threads
of work; 19: clients and payments; 20: what real use showed; 21: the end) and fit them around the new parts. Decide the order, merge or cut by
the "cut first" lines, keep each sprint to about 50 hours at most, and say what goes into the backlog. Keep the rules of the plan: no real money or
orders leave the app, nothing is approved by a sentence (D81), the AI never calculates or decides, model names only in configuration, tests never
call a real model, costs ($0.50 a day, $5 a month) stay.

HOW TO WORK:
1. Check the plan against the code, then write the boards (plan/sprints/sprint-16.md to sprint-21.md), the roadmap and the backlog on a branch
   `plan-group-3` made from `sprint-15`. Commit and push; do not merge into main.
2. Ask me ALL open questions in one message, each with your recommendation, and stop. Put new decisions in plan/decisions.md (from D130).
3. When I answer and write "go", build the sprints one after the other, each on its own branch, with commits, green CI and a report.
   Stop only if something costs money, breaks a rule of the plan, or cannot go on without me; otherwise take your recommendation and write it down.
4. At the end: one short review for the whole group (plan/reports/group-3-review.md), a list of what I should try (60 minutes at most), the demo
   script, and the prompt for the last group.
```
