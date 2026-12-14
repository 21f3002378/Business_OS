# Sprint 13: Control room and credits (draft)

**Status:** draft of 2026-12-14. The goal and the place in the plan are agreed (D92), the wish itself too (D91), the details below are not. When sprints 9 to 13 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** must. **Size:** about 52 hours. **Ready by, at the latest:** Tuesday, 5 January.
**Goal:** Mohit sees how the whole app is doing and what each owner uses, and an owner pays for work with credits.
**Checkpoint:** the credits of an owner run out, and the AI employees stop with a clear message. The owner asks for more. Mohit sees it in the
control room and presses "Paid, add credits". The waiting work goes on by itself.

## What you will see at the end

1. **A control room only for you,** at its own address. Your password, and a code from an app on your phone.
2. **One page for everything:** how many owners, companies (real and sample), AI employees and people; work done, failed and waiting today; AI calls,
   tokens and cost today and this month; and whether everything runs.
3. **A list of all owners:** their companies, employees, tokens, cost, credits used and left, when they were last here. There you add credits, set a
   limit or block a login.
4. **Settings for the whole app:** limits, free credits at the start, the price list, which AI works, a notice for everybody.
5. **For the owner, a wallet:** credits left, what each piece of work cost, what it will cost before it starts, and a warning when only a fifth is left.

What it would show today, from the laptop: 4 logins, 21 companies (20 of them samples), 91 AI employees, 28 people, 432 pieces of work and 503 calls
to an AI.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S13-01 | Plan | Mohit's answers in `decisions.md`. Also: the one exception from "every query belongs to one company" | `conventions.md` says where it is allowed | 1 |
| S13-02 | Backend | **The admin,** with a second step at the login, and a log of everything the admin does | Only a command on the server can make an admin. Every address of the control room answers "not found" to everybody else (test over all routes) | 5 |
| S13-03 | Backend | **The numbers:** for each day, login, company, kind of work and AI model | Equal to what was saved for every AI call. No customers, no amounts of a business, no texts (a test looks at every field) | 7 |
| S13-04 | Frontend | **The pages:** everything, owners, one owner, companies | Readable on a phone too (tests) | 8 |
| S13-05 | Full stack | **Does everything run?** Waiting and stuck work, failures of today, the AI service, the last backup | A worker that was switched off is seen within two minutes | 4 |
| S13-06 | Full stack | **Settings for the whole app** | A change works without a new start, and is in the log. Keys never stand on a page | 5 |
| S13-07 | Full stack | **Logins:** invitation, a link for a new password, blocking, a limit for each | One owner can no longer use up the calls of the day for everybody, as it is today | 4 |
| S13-08 | Backend | **The book of credits:** entries are only added, never changed, and the balance is their sum. Prices with a date | Work that failed costs nothing. Delivered twice costs once. Two workers at the same time cannot go below zero (tests) | 6 |
| S13-09 | Full stack | **The wallet of the owner** | The price stands on the button before the work starts; the list shows every credit that went away (tests) | 5 |
| S13-10 | Full stack | **At zero** only AI work waits | Reading, approving and writing down still work. After new credits the waiting work starts by itself (tests) | 3 |
| S13-11 | Full stack | **"Ask for credits",** and "Paid, add credits" with a note how it was paid | Both are in the log (tests) | 2 |
| S13-12 | Review | Demo script, CI, report | CI green | 2 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **Subscription, or by use?** | **Credits for finished work,** like recharging a phone. Small owners know that, and they only pay when something was done. A monthly package can come later, when we know how much is used |
| **What costs credits?** | Work that an AI employee finished. Looking, approving and writing down are free. Talking to Aditi is free up to a number of questions a day |
| **How much?** | Not now. The AI behind a piece of work costs only 2 to 17 paise ([measured](../research/other-apps.md)), so the price has to pay for the server and for Mohit's time. An example to talk about, not a decision: 1 credit is ₹1, a quote 5, a restock 10, 100 free at the start. In the demo we ask the owners |
| **A wallet for each company, or for each owner?** | One for each owner, for all own companies |
| **What may the admin see?** | Numbers, names of companies and kinds of business. Never stock, money, customers or talks. An owner must be able to trust this |
| **Do credits get old?** | No, while we test |

## The next demo, 6 to 8 January

Owner 1, Owner 2, and somebody who has not started a business and has never seen the app (D96). 45 minutes each, with the
[guide](../research/owner-tests/test-guide.md) brought up to date. Before them Mohit looks at sprints 9 to 13 alone, about 60 minutes (D94).

| Check | Good enough if |
| --- | --- |
| Points for "this is like my business" | 4 of 5 on average (3.5 last time) |
| Each writes down one day alone | Under five minutes |
| "Would you use it tomorrow?" | Two of three say yes |
| "What would you pay, and for what?" | We only listen. It decides the price list |

What they miss decides the order of sprints 16 to 19.

## Builds on

Every AI call is already saved with company, employee, model, tokens and cost (`run_steps`), and booked before it is made under a lock
(`gateway/limits.py`). Credits use the same idea. The library for logins (Flask-Security) has a second login step. Today all limits count for
everybody together.

## Cut first

The notice for everybody, then the page "Does everything run?" in its long form, then blocking.

## Not in it

Real payments, and recharging in test mode (sprint 17); letting Mohit look into a company to help; a bill with tax for credits. Before the first real
payment Mohit asks a chartered accountant.
