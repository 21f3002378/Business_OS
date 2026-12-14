# Sprint 11: Write it down (draft)

**Status:** draft of 2026-12-14. The goal and the place in the plan are agreed (D92), the details below are not. When sprints 9 to 13 are
planned as one group, the agent checks this board against the code and asks Mohit ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** must. **Size:** about 52 hours. **Ready by, at the latest:** Sunday, 27 December.
**Goal:** what happened today is in the app within seconds, so that the numbers are real.
**Checkpoint:** ten sentences of a normal day, spoken or typed, are written down in under five minutes. Nine of ten are right at the first try,
and nothing is saved that the owner has not seen.

**Who asked for it:** Owner 1: "Noting everything down is the basic need." The own app of Owner 1 had forms for all of it and stayed empty,
because it was too many steps. On paper there was only what was spent each day. So this must start with one sentence, not with a form.

## What you will see at the end

1. A box in the talk with Aditi and on Home: **"Bought 5 kg wax for 900 from the wax seller, paid cash."** A card shows what was understood. One
   tap saves it.
2. Several things in one sentence: "Wicks 200, tea 50, petrol 300."
3. **At most one question** back: "Which wax, soy or bees?" New goods and new sellers are made on the way.
4. **Undo** next to everything that was written down. The trace stays.
5. For a service firm: **"The client wants 10 percent less"** makes a new version of the quote. In the owner test this had no place.
6. **"Always keep ₹30,000 in hand."** Nobody may order below it without asking.
7. **Send with WhatsApp** under reminders, letters and bills: WhatsApp opens with the text, and you press send yourself.
8. A page with the numbers we had only guessed: a quote is valid for 7 days, remind after 7 days, stock for 30 days. You can change them.

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S11-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision, or a reason why it stays open | 1 |
| S11-02 | Backend | **Read one sentence:** spent, bought, made, used or wasted, sold (also "pays later", and where: shop, Instagram, market), money came in, counted, the client said something | Every amount, number and name must stand in the sentence or in the records. What is missing is asked, never guessed. English, Hindi and Hinglish (tests) | 8 |
| S11-03 | Backend | **Save it** with the functions that exist | Stock and cash are right afterwards; pressing twice counts once; history; isolation test | 7 |
| S11-04 | Frontend | **The card:** what was understood, every part can be corrected by hand | Nothing is saved before the tap. Several things in one sentence become several lines (tests) | 5 |
| S11-05 | Backend | **New things on first mention:** goods, sellers, customers | No doubles: "wax" next to "Soy wax" is asked (tests) | 3 |
| S11-06 | Full stack | **Undo** with a reason | It books the opposite, and the first entry stays visible. If it cannot be undone any more, it says why (tests) | 4 |
| S11-07 | Frontend | **A short form without AI** for each kind, three boxes at most at the start | Works when the AI is off or the owner said no to it (tests) | 4 |
| S11-08 | Full stack | **Always keep an amount in hand,** and a limit for a day, not only for one order | The example of Owner 1: 50,000 in hand, 30,000 kept, so 20,000 is free. Many small orders cannot get around it (tests) | 5 |
| S11-09 | Full stack | **The client wants a change,** after the quote was sent | The old quote stays visible, a new version waits for the owner. A letter never says "we looked at your wish" without a yes or a no to it (tests) | 5 |
| S11-10 | Frontend | **Send with WhatsApp** | The app only fills in the text. It sends nothing. Only the owner sees the number | 2 |
| S11-11 | Full stack | **The page for the guessed numbers** | They are used everywhere instead of fixed ones. New companies start with 7, 7 and 30 | 3 |
| S11-12 | Measure | **30 sentences with a known result,** in three languages | 27 of 30 right at once, none saved wrong without being seen | 3 |
| S11-13 | Review | Demo script, CI, report | CI green | 2 |

## To decide at planning

| Question | Recommendation |
| --- | --- |
| **Is "Send with WhatsApp" a message that leaves the app?** The rule says that none does | It is not the app that sends, it is the owner in WhatsApp. So yes, build it. It needs Mohit's yes |
| **Which amount must always stay in hand at the start?** | None until the owner sets one. No owner has given us a number that is true for others |
| **Does the owner count the cash box in the evening?** | Offer it as one of the sentences: "In the box: 4,300". The app shows the difference and asks nothing. Ask Owner 1 how the day is closed |
| **Can Owner 1 look at it for 15 minutes?** | Yes, if there is time: one real day, written down in a sample company |

## Builds on

`packs/inventory` (`make_product`, `adjust_stock`, `place_purchase_order`, `create_sales_order` and more), `services/ledger.py`,
`core/spoken_numbers.py`, `packs/client_work/change.py` (reads "10 percent less" before a quote is sent), `services/finance.py` (cash after a
purchase), `services/policies.py` (limits). The functions for stock, purchases and sales are tested, but no page reaches them today.

## Cut first

The limit for a day (the amount to keep stays), then counting, then the page for the guessed numbers.

## Not in it

A photo of a bill (sprint 20); an import from a bank; tax; reading messages from WhatsApp.
