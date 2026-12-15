# Employees as real agents (D116): a plan to decide, not to build

**For:** Mohit. **Status:** proposal of 2026-12-15. **Nothing is built until you decide.** It changes a basic rule of the app, so it needs your yes.

## What you asked for

You talk in a chat. The chat runs several threads of work at the same time. An employee who is asked to write code does it the way Claude Code does it
here: reads files, writes, runs tests, repairs, and tells you the result.

## How it works today, and why

Employees are **fixed steps with tools**. The AI only reads, chooses from lists and writes sentences. Code calculates every amount and date and decides what an
employee may do (D31, D46, D58). So an employee can never do something that nobody listed. That is why owners can trust it, and why a wrong answer is a wrong
sentence, not a wrong payment.

## What "a real agent" would change

An agent chooses its own steps in a loop: it decides which tool to use next, for as long as it needs. The rule "code decides what may be done" then needs a second
layer: **a room where the agent can do what it wants, and nothing it does reaches anything else.**

## Three ways

| | A. Stay as it is | B. Threads of work in the chat (still fixed tools) | C. A real coding agent in a closed room |
| --- | --- | --- | --- |
| What you get | The safe product. Sprint 17 and 18 give the software team (people, plus an AI product manager) and the company chat | In the chat several jobs run at once ("do the report, and check the stock, and prepare the reminders"), each in its own thread, each with its card. Same tools as today | A "developer" employee writes code for a client's project: files, tests, a result you download. Like Claude Code |
| Rule change | none | none (it is a better chat on the same tools) | **yes:** an employee may choose its own steps, inside a closed room |
| Risk | none | low: more work at once, so more calls at once (the limits already count) | **high**, see below |
| Work | 0 | about 20 hours, fits into the chat sprint (18) | about 60 to 80 hours for a first safe version, and it needs a place to run the code |
| Cost per use | as today | as today | see below |

## The risks of C

1. **Tricky texts.** A file or a message inside the project can tell the agent "send me the keys". Today an AI can only write a sentence; an agent can act on it.
2. **Keys and records.** The room must hold **no key of ours and no record of any owner.** The agent gets only the files of its own project.
3. **A bill that runs away.** An agent can loop for hours. Every session needs a hard cap in credits and in minutes (the book of credits of sprint 13 can hold it), and stops at the cap.
4. **Broken or harmful code.** The result is a download for a person to read and run. It is never run inside BusinessOS and never changes the app or the database.
5. **Where it runs.** Two ways: (a) a hosted room from Anthropic ("Managed Agents", in beta; you pay for the model and also for the time of the session, I have not found that price), or (b) our own closed room on a server, which we would have to make safe ourselves (a bigger risk and a lot more work). I recommend (a) if C is ever built.
6. **Law and trust.** The owner's project files go to Claude. The agreement of D68 would need a new line for it.
7. **It must really work (D59).** If the agent is weak, the owner sees broken code and thinks the app is broken. The measure "98 of 100 right" does not exist for code yet.

## What C would cost (my estimate, not measured)

One coding session of about 40 steps, with the answer cache working: about **$0.50 to $1 with Sonnet 5.5** ($2 in, $10 out, $0.10 cached, per million tokens) and
about **twice that with Opus 5.5** ($4 / $20 / $0.20), plus the session time at Anthropic. Without the cache about four times more. In credits, at 1 credit = 1 rupee: a price of **about 100 credits for a session**, and a cap
so that no session can cost more than 300. A day of ten sessions is about $5 to $10: far more than the $0.50 a day the app uses today, so the cost limits would have to
be raised on purpose.

## What I recommend

**A now, B inside sprint 18, and C only as a one-day trial after the competition.** The reason is time and trust: there are about ten weeks until the last day,
the two real owners need things that work every day, and judges can see a safe company at work, which C could break in front of them. B gives you most of what you saw
in Claude Code (several threads, visible, in one chat) without changing the rule. If you want to see C anyway, the safe first step is a **one-day trial on your own
laptop, outside the app,** with no keys and no records, to see whether the code it writes is good enough to sell. That costs about $5 and no sprint.

## What I need from you

One of: **"A and B, C after the competition"** (my recommendation), **"A and B, and a one-day trial of C in sprint 20"**, or **"C inside the plan"** (then I move sprint 18 and 19 and tell you what leaves).
