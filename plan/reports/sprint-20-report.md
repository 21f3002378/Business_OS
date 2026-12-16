# Sprint 20 report: Hindi and payments

Built on branch `sprint-20` (from `sprint-19`; local commits, pushed with the whole group, D130).

## Done

| Task | What |
|---|---|
| S20-02 | **Language per login** (`en` or `hi`): `PUT /me/language`, the account menu has two buttons. Fixed words of Home, My work, work cards, attendance, the writing panel and the menu come in Hindi (`src/i18n/hi.json`; a missing word falls back to English). |
| S20-03 | **Writing card in Hindi.** The Hindi sentence and a before/after list of cash and stock are separate fields (`words`, `changes`); the English sentence is unchanged, so the "this changed since you looked" check still works. Registered for spent, came in, bought, sold, made, used. Day words in Hindi. |
| S20-04 | **Way of payment of a quote**: before, in parts, after. The client's yes is recorded per part; the next part needs the yes of the one before (409 `client_not_ok`). |
| S20-06 | **Bills that repeat each month**: made on their day, caught up after days off (max 12 months), pause/resume/end; each bill waits for the owner's yes. New `Pack.daily` hook. Panel "Bills each month" on the Clients page. |
| S20-07 | **Asking after a quote**: after 7 days without an answer a text is written (once), with a WhatsApp button. |
| S20-08 | **How the money came** (cash, bank, UPI, card, other): chosen in "Money came in"; totals by way at `GET /ledger/money-in-ways`. |
| S20-09 | `tests/test_sprint20_checkpoint.py`. |

## Differences from the plan

- A quote has at most **3 parts** (plan said 5): the part keys are start, middle, end.
- A job paid **before** counts as earned at once (it has no end part).
- **Hindi card notes** ("A new item … will be added") stay in English. Server sentences stay in the language they were written in.
- The setting `follow_up_after_days` (default 7) has no screen yet.
- Resuming a paused bill **skips** the months of the pause.
- The bills panel lists, pauses, resumes and ends; **adding** a bill has no screen yet (the API exists).
- The page for "money this month by way" is not built; the numbers are in the API.

## For Mohit

Read the Hindi text once (about 10 minutes) and say which words to change.

## Checks

Frontend: lint, 568 tests, build green. Backend: ruff clean; sprint 20, talk and writing tests green. Full backend run happens at the end of sprint 21.
