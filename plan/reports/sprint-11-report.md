# Sprint 11 report: write it down

**Sprint:** 11 of 21, 2026-12-15. Board: [sprints/sprint-11.md](../sprints/sprint-11.md). Branch `sprint-11` (from `sprint-10`), not in `main` yet.
**Goal:** the owner says what happened in a sentence, or fills in a short form, and it is written down right, with undo.
**Checkpoint:** ten sentences of a normal day written down; nine of ten right at the first try; nothing saved that the owner has not seen.
**Mohit tries it after sprint 13** (D94).

## Result in one paragraph

The core is done and measured: **30 of 30 test sentences gave the right card** at the first try (English, Hindi, Hinglish; 5 with several
things, 4 with something missing, 4 questions that must give no card), and the check saved nothing. The owner writes in the box on Home
("Ask, or write down what happened") or fills in a form. Aditi, or code alone for a simple English sentence, says it back as a card.
**Nothing is saved before Save**, a second press counts once, and **Undo** takes it back with a reason (nothing is deleted; goods used up
meanwhile stop the undo, and say so). Seven kinds: spent, money came in, bought, sold, made, used, counted. Three tasks were moved to the
backlog (see below) so that this could be played.

## What was done

| Task | Result |
| --- | --- |
| S11-02 reading | `core/reading.py`: code reads simple English sentences; for the rest the AI only copies words ("₹2k", "kal"); code makes paise, quantities, days. "kal" is yesterday; the future is refused; at most 60 days back |
| S11-03 saving | `services/writing.py`: all of a sentence or nothing; the card is made again inside the saving and must say the same words as the one the owner saw; same tap id = once (also two at once) |
| S11-05 new things | Goods, sellers, customers on first mention; "Rose candles" next to "Rose candle" is asked, never guessed; missing goods are added first as "Found while writing down" |
| S11-06 undo | Money, purchase, sale, made, used, counted; the records check (`check_records`) agrees after every save and undo in the tests; undone movements do not count as use |
| S11-04, S11-07 pages | The card, the forms (work without AI), the list "Written down lately", the box on Home |
| S11-08 | Keep an amount in hand (Control, This company): an order that would leave less is always asked, also under "allow" |
| S11-10 | "Send with WhatsApp" under the payment reminders (only the owner reads the number; the app sends nothing) |
| S11-12 | `flask --app wsgi check-writing`: 30 of 30, 58 calls, about 1.3 US cents |
| Helper (Opus 5.5) | Attacked saving and undo: 9 real bugs (counting on a past day, a paid-again bill, a separately written payment cancelled by an undo, bills dated later, the "seen" words not covering the bill split, double new names, odd values giving errors, a material sold, price rounding). **All fixed with tests** |

## Moved to the backlog (not done)

The client wants a change after a quote (S11-09), the page for the guessed numbers (S11-11), the limit for a day, and WhatsApp under quotes
and invoices. They are in [backlog.md](../backlog.md). Two small differences from the board: the card shows words and notes, not a before-and-after table;
the card's sentences are in English.

## Checks

Backend 1869 tests (1788 after sprint 10), frontend 479 (468), lint, format and build clean. The agent played it in a browser: a sentence on Home,
the card, Save, Undo with a reason, then the form: it works, no errors in the console. Mohit tries it after sprint 13.
