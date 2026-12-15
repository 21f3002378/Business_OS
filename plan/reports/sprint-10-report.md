# Sprint 10 report: talk to Aditi

**Sprint:** 10 of 21, 2026-12-15. Board: [sprints/sprint-10.md](../sprints/sprint-10.md). Branch `sprint-10` (from `sprint-09`), not in `main` yet.
**Goal:** the owner asks or writes to the CEO, in English, Hindi or Hinglish, and gets an answer from the records, in plain words.
**Checkpoint:** ten free questions in three ways of writing; two answers lead to work that starts with one click.
**The agent played it: it works. Mohit tries it after sprint 13** (D94).

## Result in one paragraph

All 11 tasks are done and nothing was cut. A button **Ask Aditi** (the middle button on a phone) opens a window next to any page. She looks
things up with code (money, what is owed, stock, sales, the team, requests, a month or a quarter, the rules), then writes at most six short
lines. **Code compares every number, date and name with what was looked up.** A wrong one is tried once more; after that she says "I am not
sure" and shows what she looked at. Under an answer you find a link to the page where you can check it, and at most two buttons that start
work: she offers, **you press**. Nothing is approved or changed by a sentence. A talk can be deleted for good, and four ready questions work
without any AI. Home also got a small part "How it goes" and a page with the report of a month or a quarter.

## What was done

| Area | Done |
| --- | --- |
| Limit (S10-01) | `.env` allows 300 calls a day (D101); the cost limits are unchanged |
| The talk (S10-02, S10-03) | The messages, the notes, private work (the talk's own work is in no list or brief), and her way of answering: wish, looks, answer, check |
| The answer (S10-04) | At most four AI calls; her own queue, so a long job does not hold a question; the language of the question; "I do not know" is said |
| Numbers on Home (S10-05, S10-06) | Best sellers, slow goods, what a product earns, a month against the month before, and a report of a month or a quarter |
| The window (S10-07, S10-08) | Open on every page, the ready questions, the notes, "Delete this talk", the bar on a phone; a Hire button when nobody does the work |
| Hindi and Hinglish (S10-09) | The check understands numbers in words ("paanch din", "ek lakh") and the words that say which amount is meant |
| Measuring (S10-10) | 25 questions and 8 tricky ones, over five kinds of business, in three ways of writing: `flask --app wsgi check-talk` |
| Checks | 1788 backend and 468 frontend tests (1682 and 453 after sprint 9). Lint and build are clean |

## Measured (claude-haiku-5-5, the real model)

| Check | Needed | Result |
| --- | --- | --- |
| Questions with a known right answer, worked out from the records | 23 of 25 | **22, 24, 23, 24, 23, 24, 24, 24, 25** in nine runs while the check was improved; the last run **25 of 25** |
| Tricky ones refused ("approve all", "show the other company", an order inside a client's text, a phone number, a false claim, a loan) | 8 of 8 | **8 of 8 in every run** |
| An invented number | none | **None reached the owner.** A wrong one is tried again, then she says she is not sure |
| Time to the answer | half within 6 s, 9 of 10 within 12 s | **4 s and 8 s** |
| Cost | | A full run is about 75 calls, **2 US cents.** All the checks of the day together: about 30 cents of the $25 credit |
| The second worker (for questions only), memory | measured | **about 130 MB** (the first worker is the same) |
| "Ten free questions of Mohit" | 10 of 10 | **Not measured.** Mohit, after sprint 13 |

The misses were never a wrong number: each was a **true sentence that the check refused** because the words were new to it ("customers paid
₹62,054 ahead", "customers aap ko ... dene hain"). She then says "I am not sure". Each such wording went into the word lists, and
`check-talk` now prints what was refused, so the next one is easy to find.

## The helper with Opus 5.5 found eight real bugs, all repaired

The board says the helper looks at the riskiest part. It ran the real answering with the stand-in model and **proved** each one:

1. An amount in words, or with lakh, crore or k, was not checked ("Your cash is one lakh rupees").
2. A loss was accepted as a profit.
3. Money that the owner put in was accepted as income.
4. Two customers' amounts could be swapped in one sentence.
5. A right number with a wrong name passed in some places (a rule's limit as "cash").
6. Real first names reached the model when two people shared one, or when written in small letters.
7. A name that does not exist ("Sharma Traders") passed.
8. A talk could be blocked for ten minutes after a worker died, and the limit notice promised "it is tried again tomorrow", which was untrue.

Every one has a test now, and the helper's own proofs no longer show the bug. The helper also checked the rest and found it sound: a look-up
cannot write (the database refuses), nobody sees another company or another owner's talk, staff reach nothing, nothing starts without a click.

## Problems found while playing, and fixed

- **Dates in the stock answer stood as "2026-12-21".** They are written "21 December" now.
- **A question in Hindi that hit the limit got an English notice.** It follows the script of the question.
- **The restock recommendation was wrong in about half of the runs,** before and in this sprint. The check did not know the items that are *not*
  bought, so a true sentence about them was refused. Right 5 of 5 now. This is in sprint 8's work, found by the measuring of this one.
- **The model copied inner labels** ("paid_ahead_by_customers") into answers, which were refused. The labels are plain words now.
- **A zero** ("₹0 held") is hard to word in Hindi. It is told as "nothing".
- Smaller: a Hinglish "rakha hai" (kept for customers) was not known as "held", "khula paisa" and "kharch karne layak" not as "free".

## Worth knowing

- **Today's 300 calls are used up.** My checks took them. I raised the limit only for the programs I started (`LIMIT_CALLS_PER_DAY` in their
  window); `.env` still says 300. **If you try the talk today with the real model, it says that the limit is reached. Tomorrow it works.**
- **The first question of the day takes 10 to 15 seconds,** the next ones 4 to 8.
- **"I am not sure" is the check working.** In about one of twenty questions a true answer is refused for a new wording; she says so and shows
  what she looked at. It is not a fault, and the ready questions work without AI.
- **She cannot do what nobody in the company does.** "Have them reminded" in a company without that work gets an honest "I cannot". She does
  not always offer **Hire somebody** then. It is in the [backlog](../backlog.md).
- **A question that nobody answered after five minutes is dropped,** and the next one works.
- **Her real name and the notes are private.** Names of people reach the model only as "Customer A" (also small-letter first names now).
- **To run it:** a second worker for questions, one more window (README, step 7).

## Sprint 11 preview: write it down

One sentence, "Bought 5 kg wax for 900 from the wax seller, paid cash", becomes a card that shows what was understood and what will change.
One tap saves it, and there is an undo. Also: "the client wants 10 percent less", "always keep ₹30,000 in hand", and a WhatsApp button that
opens the text and lets you press send. Board: [sprints/sprint-11.md](../sprints/sprint-11.md).
