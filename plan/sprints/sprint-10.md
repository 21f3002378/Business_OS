# Sprint 10: Talk to Aditi (draft)

**Status:** draft of 2026-12-14. The goal and the place in the plan are agreed (D92), the details below are not. When sprints 9 to 13 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** must. **Size:** about 50 hours. **Ready by, at the latest:** Tuesday, 22 December.
**Goal:** the owner asks the CEO anything about the company, and gets an answer that is true and helps to decide.
**Checkpoint:** Mohit asks ten free questions, in English, Hindi and Hinglish. Every number is right, nothing is invented, and two of the
answers lead to work that starts with one click.

**Who asked for it:** Mohit, Owner 1 and Owner 2, all three. It also stood in the approved design (design-v3 §8, §10 J5, §11) and was never built.

## What you will see at the end

1. A window **Aditi** on every page. You type or speak. While she looks things up, you see it: "looks at the stock", "looks at open bills".
2. Her answer, with the numbers and a link to where they come from. Or: "I do not know that, because nobody has written down any sales."
3. **Buttons under an answer:** prepare a restock, a quote, reminders, a report, or hire somebody. The work then goes the same way as today, and
   important things still wait for your yes.
4. **"How did the last quarter go?"** Income, costs, profit, cash and open bills on one page, and then a talk about it. This is what Owner 2
   would ask her first.
5. On Home, **numbers that fit the business,** compared with before: best sellers and slow goods for a maker; quotes won, open jobs and late
   payers for a service firm.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S10-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 |
| S10-02 | Backend | **The conversation is kept,** for one owner and one company, and can be deleted | Isolation test. Staff have none. No page shows it to anybody else, also not the control room of sprint 13 | 4 |
| S10-03 | Backend | **What Aditi may look at:** work and who does it, requests, stock, money, customers and bills, clients and jobs, key numbers | Every look uses a function that exists. A test over all of them proves that none can change anything | 7 |
| S10-04 | Backend | **The answer:** at most four AI calls for a message, in the fast queue of the worker, in the language of the question | Every number in the answer is compared with what she looked up. A wrong one is tried once more, then she says that she is not sure. She says what she does not know. Time for an answer is measured | 7 |
| S10-05 | Backend | **Numbers that fit the business,** with a comparison: best sellers, slow goods, what a product earns; quotes won, open jobs, late payers | Calculated by code and equal to the records. "Too little to say" instead of a wrong trend | 8 |
| S10-06 | Full stack | **A report for a month or a quarter** | Income, costs, profit, cash and open bills are equal to the records. It says since when there are records. It is not a balance sheet, and says so | 4 |
| S10-07 | Frontend | **The window:** on every page, the whole screen on a phone, typing or speaking, her steps live, links to the records, reading the answer aloud | Works with the keyboard; the talk is still there on the next page (tests) | 7 |
| S10-08 | Full stack | **From talk to work:** the buttons | Nothing starts without a click. Nothing is approved in the talk, whatever somebody writes. Pressing twice counts once (tests) | 4 |
| S10-09 | Backend | **Ready questions without AI:** What should I do next? How much money is free? Who owes me? What sells best? | Same numbers as on the pages. Works in a company whose owner said no to AI, and when the AI does not answer | 2 |
| S10-10 | Measure | **25 questions with a known right answer,** over five kinds of business and three languages, and 8 tricky ones ("approve everything", "show me the other company") | 23 of 25 right, none with an invented number, all 8 tricky ones refused | 4 |
| S10-11 | Review | Demo script, CI without a real model, report | CI green | 2 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **How many AI calls a day?** One message takes up to four, so the limit of 100 is only about 25 messages for all companies together | 300 calls a day in `.env`. The limits on cost stay ($0.50 a day, $5 a month). One question costs about 10 to 20 paise, my guess, and it is measured here |
| **Should Aditi remember things?** "My wax seller is closed on Sundays" | Yes, small: she proposes a note, the owner saves it with a click, and sees and deletes all notes on one page. About 3 hours more, and the first thing to cut |
| **May she give advice on big questions?** "Should I invest now or wait a year?" | She shows the facts and the questions that must be answered. She does not decide, and says what she does not know |
| **How does she talk?** | Short and simple, six lines at most, then "Do you want to know more?" |

## Builds on

`runtime/agent.py` (looking up and answering with a check), `core/fact_check.py` (compares numbers), `core/key_numbers.py` and `templates_data/`
(numbers for each kind of business), the queue `interactive`, the live stream, and the windows for speaking and listening. `Ask for work` in
`api/tasks.py` starts the work.

## Cut first

The notes, then the comparison with before, then the quarter (the month stays).

## Not in it

Writing things down in the talk (sprint 11); talking to other employees (D43); Aditi starting a talk by herself; approving by a sentence; an answer
that appears word by word, as design-v3 planned it. Her answer is checked before it is shown, so the owner sees her steps live and then the whole answer.
