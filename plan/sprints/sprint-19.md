# Sprint 19: Clients and payments (draft)

**Status:** draft of 2026-12-15. It is the old sprint 17, moved here after Mohit's review of group 1, with the link for a client from the old sprint 16. The
order of 16 to 19 is confirmed after the demo and the first week online (D92).
**Need:** could. **This is the first sprint to leave out** if time gets short. **Size:** about 44 hours. **Ready by, at the latest:** Saturday, 13 February.
**Goal:** a client may pay before, in parts or every month, sees the quote through a link, and nothing is forgotten.
**Checkpoint:** one client pays a third before the work and says yes after each part through the link. Another one gets a bill every month without anybody
thinking of it. A quote without an answer is followed up after a week.

**Who asked for it:** Owner 2: "Everything in advance, in parts or monthly, whatever the client wants", and the fear that a client says at the end "I do not
like it" and pays nothing; a place where clients see their quotes. Owner 1 and the interviews: fees for classes.

## What you will see at the end

1. **The way of payment for each quote:** everything before, in parts with a yes of the client after each one, or after the work.
2. **A link for each quote:** the client reads it, says yes, or asks for a change.
3. **Bills that repeat every month,** for support, classes or rent.
4. Kabir **asks after a quote** that nobody answered.
5. In Money: **who pays late,** and which kinds of payments there are.
6. **Recharging credits in a test shop:** the whole way, without real money.

## Tasks (draft)

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S19-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S19-02 | Full stack | **The way of payment** for each quote (old S17-02) | The parts always add up to the total; today's rule (two parts up to ₹50,000, else three) is a proposal that can be changed (tests) | 7 |
| S19-03 | Full stack | **The link for a client** (old S16-06): cannot be guessed, shows only this quote, ends with it. "Yes" and "I want a change" do the same as the owner's buttons. The first page of the app that a stranger opens: a limit per hour, no login, nothing else of the company | Tests, and one careful look by the helper (the riskiest part) | 7 |
| S19-04 | Full stack | **The client says yes after each part** (old S17-03), by the link or written down by the owner | The next part starts after it (tests) | 3 |
| S19-05 | Full stack | **Bills that repeat** (old S17-04) | Each month once, also when the app was off that day; pause and end; the owner says yes to the first (tests) | 8 |
| S19-06 | Backend | **Asking after a quote** without an answer (old S17-05) | Once, after the days in the settings, as a text to send (tests) | 3 |
| S19-07 | Full stack | **Who pays late,** kinds of payment in Money (old S17-06) | Equal to the records (tests) | 4 |
| S19-08 | Full stack | **Recharging in test mode** (old S17-08), Razorpay test keys pasted by Mohit | A pretend payment fills the credits once, also when the message of the payment service comes twice. Real cards are refused (tests) | 7 |
| S19-09 | Review | Demo script, CI, report | CI green | 4 |

## To decide at planning (group 3)

| Question | Recommendation |
| --- | --- |
| **Which payment service?** | Razorpay, because its test mode works without papers. Real payments only after the competition, and after a talk with a chartered accountant. Its test keys are pasted by Mohit, like the others |
| **What if a client does not pay?** | The app tells the owner and prepares a text. Stopping the work is always the owner's decision (research rule 4) |
| **May the app send e-mails?** | Not in this plan. WhatsApp with the text ready stays the way (D103) |

## Builds on

`packs/client_work/figures.py` (`split`), `jobs.py`, `invoices.py`; `services/receivables.py`; triggers with a date; the book of credits from sprint 13; the open address of sprint 15.

## Cut first

Recharging in test mode, then kinds of payment, then asking after a quote.

## Not in it

Tax on bills; late fees; real payments; a budget for each department (old S17-07); e-mails (old S17-09); a room for clients with a chat.
