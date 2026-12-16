# Group 3 review: sprints 16 to 21

**Written:** 2026-12-16. Branches `sprint-16` to `sprint-21` (each on top of the one before). Pushed and merged into `main` only when everything is green (D130).

## What can be done now

| Sprint | What you can do |
| --- | --- |
| 16 Your team, your way | Only the CEO must exist. Choose for every other post: AI employee, a person, or nobody yet. The CEO says what waits when a post is empty. Without your yes to the AI, the talk never ends in a wall. [report](sprint-16-report.md) |
| 17 Stronger AI, and skills | Choose how strong the AI of each employee is (light, normal, strong) with the price in credits first; skill packs for people; two employees never remind the same customer. [report](sprint-17-report.md) |
| 18 A software team | A line of business "You build software for clients" with a product manager and a scrum master; people for developer, tester and reviewer; the product manager splits a job into pieces; the board of a job; present and absent; the morning list; "This was wrong". [report](sprint-18-report.md) |
| 19 The company chat | A room for the company, each department and each job; people and AI employees together; give work in a room; `@CEO` and `@product_manager` answer the owner. A message never approves. [report](sprint-19-report.md) |
| 20 Hindi and payments | Each login chooses English or Hindi; the card that says it back is in Hindi with before and after. Quotes paid before, in parts or after; the client's yes after each part; bills that repeat each month; a text after a week without an answer; how the money came (cash, bank, UPI, card). [report](sprint-20-report.md) |
| 21 Ready to show | `flask --app wsgi demo-fresh EMAIL` makes three sample companies up to today; the control room shows all companies and the models; the [demo script](../demo-script.md) with Plan B; [honest answers](../honest-answers.md); the README is up to date. |

## Checkpoints

| Sprint | Checkpoint | Result |
| --- | --- | --- |
| 16 to 20 | Each sprint's checkpoint test, played through the app's services | Green (`test_*checkpoint*.py`, `test_sprint20_checkpoint.py`) |
| 21 | `demo-fresh` twice in a row | Green in a test (`test_demo_fresh.py`): the same three samples twice, a real company untouched, no password in the output. By hand: **not played by me** (needs your login) |
| 21 | Demo script played twice, laptop and phone width | **Not played by hand.** Parts of it are covered by tests; please play it once (see "What you try") |
| 21 | All checks green | Backend: ruff clean, `pytest -n 4` see the numbers below. Frontend: lint, 569 tests, build green. Migrations from an empty database and one step down and up: green |

Numbers of the last full run: see the end of this file.

## What the agent decided on the way

- Max **3 parts** for a quote (start, middle, end), not 5. A job paid **before** counts as earned at once.
- Hindi card: the Hindi sentence is a separate field; the English sentence stays so that "this changed since you looked" still works. Notes stay English.
- A staff login that asks the CEO in a chat gets a fixed line from code ("Only the owner can ask ..."), because the talk is the owner's (D109).
- Lines in the chat about work not given in a chat are for the owner only (no amounts for staff).
- `demo-fresh` uses the made-up records of any business for the service and software firms (no second scenario file), and the candle scenario for the first.
- The models page of the control room lives in `app/runtime/` (a test says only the runtime, the gateway and the command line may use the gateway). It shows no key and no address.
- Tests that were flaky (a random "first" member in `test_talk_contacts`, an unsorted list in a payments test) were made steady.
- No account was made, nothing ordered, no price accepted, no real model called.

## Left open (also in the prompt for group 4)

A screen for "follow up after how many days"; a screen to add a bill that repeats; a page "money this month by way" (the numbers are in the API); more than 3 parts; notes of the card in Hindi; the small card that can lie over a desk in a full office (D128).

## What you try (60 minutes at most)

1. **Start fresh (5 min):** in `backend` run `flask --app wsgi demo-fresh you@example.com` (set `BUSINESSOS_USER_PASSWORD` first if the login does not exist; type it, I never see it). Open the app: three sample companies.
2. **Your team (10 min):** make a new company with a sentence, tick who is AI, leave the CEO. Open an employee, **Job**: add a duty of your own; choose the AI level and read the price first.
3. **Software firm (10 min):** open "Pixel Forge Software". **Clients**: an enquiry, choose "How will the client pay?", prepare a quote, approve. Say the client said yes, mark a part done, press "The client said yes to this part".
4. **Chat (10 min):** open **Chat**, a job room. Write `@CEO what is open?`. Give work to a person and to an AI employee. See that nothing is approved by a message.
5. **Hindi (10 min):** account menu, **Hindi**. Look at Home, My work, and write "Paid 2,000 for rent yesterday". **Tell me which words are wrong or strange.**
6. **Money (5 min):** **Money**, "Money came in" and choose UPI. **Clients**, "Bills each month" (pause one).
7. **Control room (5 min):** **Companies** and **Models** tabs.
8. **Plan B (5 min):** stop the worker and see the red line in the control room; start it again.

## Steps that need you (left for later, D132)

- Type the demo login password once when `demo-fresh` asks (never printed or saved).
- Read the Hindi once (about 10 minutes) and say what to change.
- Try the app with the list above; show your friend and write down what he says.
- The server for hosting (show the price first, then your yes), Razorpay test keys or any payment that needs a key from you, the client's own link.
- The video and the pitch.
- Say "measure" when you want `check-splits` and `check-all` run with the real model (it costs; the strong model Claude Sonnet 5.5 costs $2 / $10 per million words and is only used after you see this).

## Numbers of the last full run (2026-12-16)

- Backend: `ruff check .` and `ruff format --check .` clean; `pytest -n 4`: **2265 passed, 2 skipped** (pg_dump is not on this laptop; one kind of business has no invoices to watch).
- Frontend: `npm run lint` clean; `npm test`: **569 passed** (70 files); `npm run build` green.
- Migrations: from an empty database to the newest, then one step down and up: green.
- The browser check in "smoke" mode and the demo played by hand were **not** done by the agent.
