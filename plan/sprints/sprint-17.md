# Sprint 17: Clients and payments (draft)

**Status:** draft of 2026-12-14. The goal is agreed (D92), the order of 16 to 19 and the details below are not. When sprints 16 to 19 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** should. The order of 16 to 19 is decided after the next demo. **Size:** about 45 hours. **Ready by, at the latest:** Monday, 1 February.
**Goal:** a client may pay before, in parts or every month, and nothing is forgotten.
**Checkpoint:** one client pays a third before the work and says yes after each part. Another one gets a bill every month without anybody thinking of it.
A quote without an answer is followed up after a week.

**Who asked for it:** Owner 2: "Everything in advance, in parts or monthly, whatever the client wants", and the fear that a client says at the end "I do not
like it" and pays nothing. Owner 1 and the interviews: fees for classes, and money that must not all be spent.

## What you will see at the end

1. **The way of payment for each quote:** everything before, in parts with a yes of the client after each one, or after the work.
2. **Bills that repeat every month,** for support, classes or rent.
3. Kabir **asks after a quote** that nobody answered.
4. In Money: **who pays late,** and which kinds of payments there are.
5. **A budget for a month,** for each employee or department.
6. **Recharging credits in a test shop:** the whole way, without real money.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S17-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 |
| S17-02 | Full stack | **The way of payment** for each quote | The parts always add up to the total. The rule of today (two parts up to ₹50,000, else three) is only a proposal that can be changed (tests) | 7 |
| S17-03 | Full stack | **The client says yes after each part** | With the link of sprint 16, or the owner writes it down. The next part starts after it (tests) | 3 |
| S17-04 | Full stack | **Bills that repeat** | Each month once, also when the app was off that day. Can be paused and ended. The owner says yes to the first one, and can then trust Rohan with the next (tests) | 8 |
| S17-05 | Backend | **Asking after a quote** without an answer | Once, after the days that stand in the settings, as a text to send (tests) | 3 |
| S17-06 | Full stack | **Who pays late,** and kinds of payment in Money | Equal to the records. "Usually pays 9 days late" only after enough bills (tests) | 4 |
| S17-07 | Full stack | **A budget for a month** | Nobody goes above it without asking. The lowest of all limits counts, also the amount that must stay in hand (tests) | 6 |
| S17-08 | Full stack | **Recharging in test mode** | A pretend payment fills the credits once, also when the message of the payment service comes twice. Real cards are refused (tests) | 7 |
| S17-09 | Full stack | **E-mail after one click** | Only after Mohit's yes. Each one is seen before. Nothing goes out alone (tests) | 4 |
| S17-10 | Review | Demo script, CI, report | CI green | 2 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **May the app send e-mails?** Until now no message leaves it | Only after a click on this one e-mail. It needs an own address with a name, which costs a little each year. WhatsApp from sprint 11 stays the easier way |
| **Which payment service?** | Razorpay, because its test mode works without papers. Real payments only after the competition, and after a talk with a chartered accountant |
| **What if a client does not pay?** | The app tells the owner and prepares a text. Stopping the work is always the owner's decision (research rule 4) |

## Builds on

`packs/client_work/figures.py` (`split`), `jobs.py`, `invoices.py`; `services/receivables.py`; triggers with a date; the book of credits from sprint 13.

## Cut first

E-mail, then the budget, then the page about kinds of payments.

## Not in it

Tax on bills; late fees; real payments; a room for clients with a chat.
