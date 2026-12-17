# What Mohit wants from BusinessOS

**For:** Mohit and every chat that plans a group. **Written:** 2026-12-17, from Mohit's own notes ("what I actually want from the app"), with the state of the code
on `sprint-28`. **Read this first** when a group is planned. Mohit may add points; keep their numbers.

## The idea in one line

An owner who cannot pay employees gets a company of AI employees who work together like a real company, and the app keeps the AI use and the work of every user
apart and logged.

## Mohit's points, and where each stands

| # | What Mohit wants | In the app today | What is missing, and my recommendation |
| --- | --- | --- | --- |
| 1 | **Research every kind of business** | 265 owner stories from 43 industries and 3 interviews (`plan/research/`); 4 templates (product maker, service firm, software firm, any business) | No complete list yet. Use India's own list of industries (NIC 2008) and start with the kinds that have the most small owners. **Next group, research step** |
| 2 | **Research every post a business has, and every kind of work in it** | 19 posts in the catalog (`backend/builder_data/company.json`, 9 AI and 10 for people); each AI post has its kinds of work in `backend/roles_data/` | Do not start from zero: free public job catalogs list jobs with their tasks. O*NET (USA, free with credit given) has about 900 jobs, each with its tasks and the tools it uses; India's NCO 2015 has the job names used in India; ESCO (EU) has skills. Map their tasks to our kinds of work and measure, for each post, how much of its work the app can really do. **Next group, research step** |
| 3 | **Ready-made agents for every post, as plug-ins** | The catalog with "Try it first", posts added and taken away (sprints 16, 25) | Grow the catalog post by post from the research. A post is offered as AI only when its kinds of work really run and are measured (D59); otherwise it is a post for a person |
| 4 | **Owners make their own agent and place it in the team** | The job card is editable (D125), the model level (D112), a budget a month (sprint 23). A new AI post cannot be made | See [below](#4-how-an-owner-makes-a-new-agent). **Next group (C1)** |
| 5 | **An office with desks, and a chart of who gives orders to whom** | The office (10 of 10, D128), the chart, a desk page for each employee (sprint 26) | The chart puts everybody under the CEO today: fixed in sprint 29 (S29-06). A desk that shows the work going on, live: next group |
| 6 | **The owner talks to the CEO, who is connected to every agent and answers everything** | Ask Aditi (sprint 10, D43): answers, how-to help, team card (25), files (28) | Aditi cannot yet take a goal, plan it, give it down the chart, check the results and sum them up. **Next group, first (C2)** |
| 7 | **Everything an employee gets in an office:** a laptop, storage, e-mail, the company's software and website, a chat with colleagues in groups and one to one | See [the table below](#7-what-an-ai-employee-needs-like-a-person-in-an-office) | Chat between agents as part of real work: next group (C3). E-mail and outside apps: after going online (C6) |
| 8 | **Does each agent need its own API? Function calling or one prompt?** | | See [below](#8-do-agents-need-their-own-api-function-calling-or-one-prompt) |
| 9 | **Access by post:** the developer never sees the money records; the CEO sees everything; the CTO does not see the CFO's work | Partly, see [below](#9-who-may-see-what) | Access by department for people with a login, and a test for every AI post: next group |
| 10 | **How real users use it; better UI and UX; can it earn money for the users and for Mohit** | 3 interviews, 2 owner tests (3.5 of 5), the demo 6 to 8 January, credits (D105, price not decided) | See [below](#10-will-it-make-money) |
| 11 | **More points can come** | | [My additions](#11-points-i-would-add) |

## 4. How an owner makes a new agent

Mohit asked: a Python file for each agent, or a document that explains how to make one?

**Neither.**

- **No Python file from the owner.** Owners cannot write Python. Worse, code an owner uploads would run on our shared server, where it could read the data of
  other companies. That is why the app never runs code that it did not ship (D122).
- **No document either.** Owners do not read documents before they act.
- **A form that writes a role file.** Every AI post today is a role file (`backend/roles_data/*.json`): its job, what it never does, its schedules, its kinds of work
  and its tools. The owner fills the same five parts in a form:
  1. the job: title, what it does, what it never does;
  2. the boss: picked by code from the chart, by department;
  3. its abilities: ticked from the list of kinds of work and tools that we built and tested;
  4. what it may see: departments and files;
  5. its budget: credits a month.

The new agent then runs on the same engine as the ready-made ones, with the same limits and checks.

**Who adds what.** We (the developers) add new abilities as Python code with tests; owners combine them. When an owner needs an ability that does not exist yet,
the app writes the wish down ("nobody can do this yet"). That list tells us which ability to build next.

This is C1 of the [stop 2 triage](proposals/outside-review-2.md), "an AI post from parts".

## 7. What an AI employee needs, like a person in an office

| A person in an office gets | The AI employee in BusinessOS | State |
| --- | --- | --- |
| A desk and a computer | The engine (the Celery worker) does its work; its desk page shows it | There |
| A job description | Its role file and the job card | There |
| A boss and a team | The chart | There; sprint 29 puts people under the head of their department |
| An access card | Its tools, given out by the gate (`backend/app/runtime/gate.py`) | There |
| A cupboard for files | Company files, for the whole company or one department (sprint 28) | There; a drawer for each employee: next group |
| A notebook | Aditi's saved notes (D102); the history of every piece of work | Partly |
| A chat with colleagues, in groups or one to one | Rooms and threads with people and AI (sprint 19); only the CEO and the product manager answer (D131) | Agents asking each other as part of real work: next group (C3) |
| E-mail and a phone | WhatsApp opens with the text ready and the owner presses send (D103) | Real e-mail after going online, each message approved (C6) |
| The company's software and website | Lists the owner asks for (sprint 27); the stock, money and client pages | A page for the business: parked |
| A calendar | The schedules of each post; reminders | There |
| A budget for expenses | Credits a month (sprint 23) | There |

## 8. Do agents need their own API? Function calling or one prompt?

**No API for each agent.** An agent is not a server. It is a row in the database (who it is, its post, its boss) plus its role file. One engine runs every agent:
- it takes a piece of work and loads that agent's role file;
- it asks the model, and lets the agent use only its own tools;
- it saves every step, with its tokens and cost.

The owner's screens talk to one API (Flask), which only creates the work. Separate endpoints for each agent would multiply the code and the security holes, and
gain nothing.

When an outside system must reach one agent later (for example a WhatsApp message to Support), a single webhook creates work for that agent. It still runs on the
same engine.

**Function calling or one prompt: both, each where it fits.** The app already uses both:

| | One prompt, one answer in a fixed form | Function calling (the model asks for tools, step by step) |
| --- | --- | --- |
| Good | Cheap, fast, easy to check | Flexible: it can look things up in several steps |
| Bad | It cannot look anything up on the way | More calls and more cost; it can go round in circles |
| In BusinessOS | The team card, the proposed list, a reminder text | The restock (stock, sellers, cash), Aditi's look-ups |
| Guard | Code checks the answer against closed lists | The agent loop (`backend/app/runtime/agent.py`) stops at limits of calls, cost and time |

The rule: use one prompt wherever it is enough, and the tool loop only where the work needs several look-ups. Code calculates and decides in both (D31, D46, D58).
This is also the usual advice for building reliable agents: start with the simplest way that works, and add steps only where they pay.

## 9. Who may see what

| Rule | State |
| --- | --- |
| Companies never see each other | There: every company route has its guard, and a test finds a missing one |
| An AI employee uses only the tools of its post; the model cannot add one | There: the gate (`backend/app/runtime/gate.py`) |
| Staff with a login see no amounts (D109) | There |
| A person sees their own desk and the desks below; the owner sees all | There (sprint 26); the links get fixed in sprint 29 (S29-07) |
| Files for the whole company or one department | There (sprint 28) |
| The CEO reads the whole company, for the owner | There |
| A person with a login sees only the records of their department (sales sees sales, not money) | **Missing.** Next group |
| A test for every AI post that it holds no tool outside its department (a Technology post never reaches money) | **Missing.** Next group (C5) |

## 10. Will it make money?

**For the owners.** The test is whether they use it every week. This is shown by the demo (6 to 8 January) and by four weeks online.

**For Mohit.** Three numbers are needed, and none is known yet:
1. What an active company costs us in AI a month. It can be measured from the saved calls (`run_steps`).
2. What owners would pay.
3. A price in credits that leaves a margin (D105: credits, price not decided).

**Proposal:** at the demo, ask each owner three questions (question 13 of the [triage](proposals/outside-review-2.md)):
- What would you pay for this a month?
- What would you stop paying for instead?
- Which three jobs matter most to you?

The cost per company is measured in the next group. Similar products should be looked at once, before the price is set.

## 11. Points I would add

1. **How we know the work is right.** Mohit's goal is 98 to 99 % right, so firms switch. The measuring suites (`check-all`, `check-splits`, `check-team`) must grow with
   every new post, and a post is offered only when it passes.
2. **Bringing in what a business already has**: Excel sheets, Tally, old WhatsApp lists. Owners will not type their history again. Today: import of goods only.
3. **The law.** India's data protection law (DPDP Act 2023) applies to customers' data, and GST rules to bills. This must be checked before real owners pay.
4. **When an agent is wrong.** The owner must see why, send it back, and teach it once. There today: approvals, "send back", the history of every step. Missing: a
   short "why" on every result.

## What this changes in the plan

| When | What |
| --- | --- |
| **Now (sprint 29)** | Nothing: repairs first. Only the three money questions are added to the demo, if Mohit says yes (question 13) |
| **The next group** (planned after the demo, with Opus 5.5) | Read this file first. Start with the research step (points 1 to 3: kinds of business and posts from the public catalogs, with what the app can do for each). Then C2, Aditi plans and gives out work, with agents asking each other as part of it (points 6, 7); C1, agents from parts (point 4); access by department and a test for every post (point 9); the cost per company (point 10) |
| **Later** | E-mail, the website and outside apps after going online (point 7, C6); AI that writes and runs code after the competition (D122) |
