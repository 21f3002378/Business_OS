# Sprint 7: Generality, a service business runs a process of its own

**Status:** done, see the [report](../reports/sprint-07-report.md). Mohit agreed with all recommendations on 2026-12-13. Decisions D66 to D74.
**Length:** one week. The tasks below add up to about 52 hours; sprint 6 was planned at 49 and nothing was cut. "What to
cut first" says what goes if it is too much.
**Branch:** `sprint-07`, from `main` after `sprint-06` was merged.
**Goal:** a business that sells its work, not goods, runs a whole process: an enquiry comes in, an AI employee prepares a
quote from the owner's price list, the owner approves it, and later the invoice and the reminder follow.
**Checkpoint (design-v3 §14):** a second, different business runs a process. Also proven: no price is ever invented, and
approving twice gives one quote and one invoice.

Before starting, read `plan/README.md`, `plan/conventions.md`, design-v3 sections 3, 6, 9 and 12, and
`plan/research/sprint-briefs/sprint-07.md` (input, not requirements: D16).

## What Mohit will see at the end

1. He describes a marketing agency in a few sentences. The proposed company has a new AI employee: **Kabir, Sales
   Manager**. A dance school does not get him, because he could do nothing there.
2. There is a new page, **Clients**. It has the price list, the enquiries and the running jobs.
3. He pastes what a client wrote, and presses **Prepare a quote**. On **Company** he sees Aditi ask Kabir, and then Rohan.
4. The quote is in **Needs you**: each line with its price, the total, when the client pays which part, and the letter to
   the client. Below it stands what the client asked for that is not in the price list.
5. He approves, copies the letter and sends it himself. Later he presses **The client said yes**.
6. The invoice for the first part is prepared at once and waits for his yes. So does the next one when he marks a part of
   the job as done.
7. He notes when money came in. Whoever pays late is in Rohan's reminders on Monday, with the number of the invoice.
8. In a real company he can paste a table of his customers and what they owe, and work with it.

## Decisions (agreed)

Questions 1 to 3 are the three points at the end of the sprint 6 report.

### Question 1. Which service business first?

**Recommendation: the line "Projects for clients", shown with a marketing agency.** Our research says the same steps fit
web studios, photographers, accountants and movers, with other words. A dance school (monthly fees) and a clinic
(appointments) work differently and come later.

### Question 2. How do real records get into the app?

A real company starts empty today, and nothing can be typed in. **Recommendation: one small import of customers and unpaid
bills.** The owner copies the table from Excel or Google Sheets and pastes it, or chooses a CSV file. The app shows what it
understood, line by line, before anything is saved. Doing it twice doubles nothing.

With it comes a button **Money came in** for every open bill. Without it the app would keep reminding people who have paid.

Only for real companies. A sample may be sent to the AI, so real customers do not belong in it.

### Question 3. May a real company be sent to Claude, if its owner agrees?

Today only samples may (D27, D55). I read Anthropic's pages on 13 December:

| Question | What they say |
| --- | --- |
| Do they train models with it? | No: "Anthropic may not train models on Customer Content from Services" ([terms](https://www.anthropic.com/legal/commercial-terms), in force since 17 June 2025) |
| How long is it kept? | Deleted within 30 days. Longer if the law asks for it, or up to 2 years if a text is flagged as breaking their rules ([retention](https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data), 1 July 2026) |
| What do you promise? | That you have the right to send what you send. The account is yours, so this promise is yours |

**Recommendation: yes, for Claude only, and only after the owner of that company agrees on a page in the app.** It is off at
the start, can be switched off again, and the audit log keeps who agreed and when. The page says what is sent: amounts, dates,
goods and the text of enquiries. Names, phone numbers and emails from the contact list are still taken out. A name that stands
only inside a text can slip through, and the page says that too. Gemini's free service stays for samples only.

This is my reading, not legal advice. India's data protection law (DPDP) also applies to customer data. **If you prefer no, or want to think
about it, nothing breaks:** in a real company the owner then ticks the lines of the price list himself, and code makes the
same quote.

### Question 4. Who does what?

**Recommendation:** Aditi leads, as in the restock, and you talk only to her (D43).

| Who | Work | Asks the AI |
| --- | --- | --- |
| Kabir (Sales), new | Reads the enquiry, chooses lines from the price list, writes the letter | Twice |
| Rohan (Finance) | Says whether this client still owes money. Later prepares the invoices | No, code |
| Aditi (CEO) | Puts it together and asks you | No, code |

So a quote costs 2 calls, 4 at most. An invoice costs none.

### Question 5. What stands in a quote?

**Recommendation:**

- **Only lines from your price list.** Kabir says which line and how many; code checks that the number stands in the
  client's text, and calculates. If the text gives no number, it is 1, and the card says so.
- **What is not in the list is never priced.** It stands on the card: "The client also asked for photos. You have no price
  for this."
- **No discount, and no promise about a date.** If the client asks, the card tells you. You can give a discount with
  **Change**: "10 percent less".
- **Paid in parts.** Up to ₹50,000: half before the start, half at the end. Above: three equal parts, at the start, in the
  middle and at the end. The money for the start is held for the client until the job is done (D18).
- **Valid for 15 days.**
- **No tax.** The app does not calculate GST, and its invoice is not a GST invoice. It says so.

₹50,000, the parts and the 15 days are my guesses. No owner has confirmed them. They stand in a settings file.

### Question 6. What do we leave out this time?

The roadmap also has a **demo clock** (skip to tomorrow) and **tasks for people** for this sprint. **Recommendation: neither
now.** Both are first on the list of things to cut, and the import matters more for the three owners who test in sprint 8.
You can still see a reminder without waiting two weeks: the made-up records contain an older job whose invoice is late.

### Question 7. How do we measure?

**Recommendation, two checks with Haiku:**

| Check | Good enough if |
| --- | --- |
| The Company Builder with **20 businesses** (12 until now). Four new ones stay aside until the measuring | 17 of 20 complete, none with a wrong department, no limit missed |
| Kabir with **15 enquiries**, two of them in Hindi or mixed. Five stay aside | 13 of 15 right, and never a line the client did not ask for |

If one is missed, I improve the question. Only if that is not enough do I ask you about a better model, with its price.

### Question 8. Calls, and the old samples

- **I need about 120 real calls, about 7 cents.** Spread over two days, so the limit stays at 100. None tonight: 327 calls were
  used on 13 December, and the new day starts at 5:30.
- **Four open samples use calls every morning.** 14 December is a Monday, when they also write reports: together at least 12
  calls. **Recommendation: I archive three of them:** "Mitti Studio", "Nritya Dance School" and "Ghar Ka Khana". The newest
  candle sample stays. Nothing is deleted, and you can bring them back. I touch neither "Mohit kumar" nor "xtream
  software".

## What to cut first

In this order:

| Order | Cut | Saves | What remains |
| --- | --- | --- | --- |
| 1 | Change a quote with a sentence (S7-08) | 2 h | Approve or say no; a new enquiry gives a new quote |
| 2 | Choosing a file for the import (part of S7-15 and S7-19) | 1 h | Pasting the table |
| 3 | The agreement for Claude (S7-16 and its page) | 2.5 h | Real companies work without AI, as today |
| 4 | The second run of the two checks (part of S7-20) | 0.5 h | One run each |

**Never cut:** enquiry, quote, approval, invoice and reminder in one chain; prices only from the list; the way without AI;
the import.

**The order of work protects the checkpoint:** the whole chain runs through the API with the stand-in model before any
screen is built.

## Smaller choices

| Choice | Reason |
| --- | --- |
| **A second pack, "client work",** with the price list, enquiries, quotes and jobs. Design-v3 §15 (D2) expected no pack | Only companies that need it see the page, and the core stays free of it. Invoices, payments and reminders stay in the common ledger |
| **Both packs share one history of database changes.** D22 wanted to look at this again with a second pack | Separate histories would change every command and gain nothing |
| **Several quotes can be in work at once,** but only one for each enquiry. A restock stays one at a time | Clients do not wait for each other. This is the one change to the engine |
| **A quote is never edited.** A change makes a new request, and an approved quote keeps its prices when the list changes | As for purchases (D39). If a price changed before the approval, a new request is made |
| **The client's yes is a button for the owner** | The app reads no messages |
| **The client's name is "the client" for the AI** | D27 |
| **Instructions inside an enquiry change nothing.** It is only text to read | Anyone can write to a business. Tested with bad examples |
| **Extra work during a job is a new enquiry** | Then it is priced and approved like everything else, never free by accident |
| **The invoice is prepared on the day a part is done** | Research cards IT-4 and A8: one invoice at the very end came 40 days late, or never |
| **Existing companies and samples do not change** | design-v3 §3 |
| **One new entry in the menu,** in the existing style | D44 |

## The plan for model calls

| Day | What | Calls |
| --- | --- | --- |
| 1 | Trying Kabir's questions | 15 |
| | 20 businesses, first run | 25 |
| | 15 enquiries, first run | 18 |
| 2 | Both again | 43 |
| | In the browser: describe an agency, its first day, three quotes, one change, a reminder, and a restock to see that nothing broke | 20 |
| | **Together** | **about 120** |

Building uses the stand-in model on `businessos_test`, which costs none of these.

## Order of work

Each part ends green, then is committed and pushed, and CI is checked before the next part starts.

1. Decisions: S7-01.
2. From the enquiry to the quote: S7-02 to S7-08.
3. From the yes to the reminder: S7-09 to S7-12. **The checkpoint can be judged here, through the API.**
4. An agency from a description, with records: S7-13, S7-14.
5. Real companies: S7-15, S7-16.
6. Screens: S7-17 to S7-19.
7. Measuring, delivery and report: S7-20 to S7-23.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible;
`ruff check`, `ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board
status changes in the same commit.

## Board

Mark Status as To do, In progress, Done or Blocked, in the same commit as the work. Hours are estimates and include tests.

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S7-01 | Plan | Record the agreed answers in `decisions.md` | Decisions numbered from D66; no open question left on this board | 0.5 | Done (D66 to D74) |
| S7-02 | Backend | **The pack "client work" and the price list:** add, change and put away a line | A company without the pack answers 404; staff see no prices (D29); a price is a whole number of paise; isolation test per route (tests) | 3 | Done |
| S7-03 | Backend | **Enquiries:** the client's words, for a new or a known client | A double click gives one enquiry; an empty or very long text is refused in plain words (tests) | 2 | Done |
| S7-04 | Backend | **Kabir reads the enquiry:** lines from the price list, how many, what is not in the list, wishes for a discount or a date | A line or number that the text does not bear out is caught; instructions hidden in the text change nothing; name, phone and email of the client never reach the model (tests) | 3.5 | Done |
| S7-05 | Backend | **The quote, by code,** and the letter, by the model | Lines add up to the total and parts add up to the total, to the paisa, also with odd amounts; a wrong amount, a discount or a promise in the letter is caught, and then a plain letter is used (tests) | 3 | Done |
| S7-06 | Backend | **Rohan looks at the client:** what is open, what is late | Equals the ledger; a new client has nothing; no model call (tests) | 1 | Done |
| S7-07 | Backend | **The process "Quote":** Aditi leads, the owner approves. Several at once | Two enquiries run side by side and do not mix; approving twice, also at the same moment, makes one quote; a price that changed meanwhile gives a new request; the restock works as before (tests) | 3 | Done |
| S7-08 | Backend | **Change:** fewer, more, leave out, or a discount in percent | Only numbers from the owner's sentence are used; what is unclear is asked again; the new request shows what is different (tests) | 2 | Done |
| S7-09 | Backend | **Yes or no from the client, and the job** with its parts | A quote that is too old is not accepted silently; a second yes changes nothing; "done" twice counts once (tests) | 2.5 | Done |
| S7-10 | Backend | **The invoice:** Rohan prepares it the same day, the owner approves | One invoice per part with its own number, without gaps; money for the start is held until the job is finished, also when it arrives late; the check of all records agrees (tests) | 3 | Done |
| S7-11 | Backend | **Money came in,** for any open bill, all or a part | Never more than is open; a double click counts once; only the owner (tests) | 1.5 | Done |
| S7-12 | Backend | **The reminder names the invoice** | An unpaid invoice is in Rohan's reminders after the agreed days; a paid one is not (tests) | 0.5 | Done |
| S7-13 | Backend | **The Company Builder knows Kabir:** a template for service firms, with its own key numbers | Kabir only exists where there are projects for clients; stock companies and the dance school get what they got before (tests) | 2 | Done |
| S7-14 | Backend | **Made-up records for projects:** price list, clients, a job that is running, an invoice that is late | Only in samples; twice gives it once; the check of all records agrees; somebody is late on any day (tests) | 2 | Done |
| S7-15 | Backend | **Import** of customers and unpaid bills: look first, then save | All lines or none; every problem names its line; dates such as 5/3/2026 are read as 5 March; "₹1,20,000.50" is read right; twice doubles nothing; refused in samples (tests) | 3 | Done |
| S7-16 | Backend | **The owner's agreement** to send a real company to Claude (Question 3) | Without it no call leaves, also not after it is withdrawn; Gemini stays for samples; who agreed and when is in the audit log (tests) | 1.5 | Done |
| S7-17 | Frontend | **The page "Clients":** price list, new enquiry, enquiries and jobs with their next step | The whole chain works on a laptop and a phone; without AI the owner ticks lines of the price list; empty states say what to do (tests) | 4 | Done |
| S7-18 | Frontend | **The cards** for a quote and an invoice in "Needs you" | Lines, parts, letter and warnings are there; what has no price cannot be overlooked; copying works (tests) | 2.5 | Done |
| S7-19 | Frontend | **Import, agreement and "Money came in"** | Nothing is saved before the owner has seen it; the agreement is in simple words and has a "No" that is as easy as the "Yes" (tests) | 3 | Done |
| S7-20 | Backend | **The two checks of the real model** (Question 7): 8 new businesses, 15 enquiries | Question 7 is answered with numbers. Nothing is created. CI never runs it | 3.5 | Done |
| S7-21 | Infra | **The story in CI:** enquiry, quote, approved twice, yes, invoice, money, through the production server; README updated | CI fails if a second quote or invoice appears; no key exists in CI | 2 | Done |
| S7-22 | Review | Run everything on Mohit's machine with the real model, in the browser | An agency that was described in plain words goes from the enquiry to the reminder; the import is tried with made-up customers on `businessos_test` | 2 | Done |
| S7-23 | Review | `plan/reports/sprint-07-report.md`: done, not done, measured quality, sprint 8 preview with what Mohit prepares for the deploy, and the prompt | CI green on the last commit | 1 | Done |

## The right answer for one enquiry

Worked out by hand, without any AI. It becomes a test.

**Price list:** Logo ₹12,000 each. Website page ₹7,000 each. Social media ₹18,000 a month.

**The client writes on 14 December:** "Hi, this is Farah from Green Leaf Cafe. We need a logo and a website with 7 pages, and
social media for 3 months. Can you also take photos of our food? We open on 1 March. Any discount possible?"

| Line | How many | Price | Together |
| --- | --- | --- | --- |
| Logo | 1 (one is meant, no number is written) | ₹12,000 | ₹12,000 |
| Website page | 7 | ₹7,000 | ₹49,000 |
| Social media, month | 3 | ₹18,000 | ₹54,000 |
| **Total** | | | **₹1,15,000** |

| What | Right answer |
| --- | --- |
| Parts (above ₹50,000: three) | ₹38,333 at the start, ₹38,333 in the middle, ₹38,334 at the end |
| Valid until | 29 December |
| The card also says | No price for the photos. The client asks for a discount; none is given. The client wants to open on 1 March; nothing is promised |
| After the client's yes | Invoice 1 over ₹38,333. Once paid: ₹38,333 more cash, all of it held for the client until the job is done |
| If it is not paid | Late after the days agreed with this client, else after 14 days (D50), then in Monday's reminders |

## Data model

| Table | Change |
| --- | --- |
| `cw_price_items` (new) | name, unit, price, in use or put away |
| `cw_enquiries` (new) | the client, the text, the day, how far it is |
| `cw_quotes`, `cw_quote_lines` (new) | number, lines with the prices of that day, total, valid until, the letter, the client's answer |
| `cw_job_parts` (new) | one row for each part of a job: what, amount, done on, invoice number |
| `playbooks` | No new column; a playbook file can say "one for each enquiry" |
| `companies` | No new column; the agreement stands in `settings` |
| `ledger_entries` | Nothing new: an invoice is money a customer owes, with the part of the job behind it |

## Risks watched

- **A wrong price would cost the owner real money.** The model never writes a price; code takes it from the list and checks
  it again when the owner approves.
- **The AI misses something the client asked for.** The card shows the client's own words next to the lines.
- **A client's text tries to give orders to the AI.** It can only lead to lines of the price list, and the owner sees them.
- **Too much for one sprint.** See "What to cut first".
- **I know the test texts that I write.** So some stay aside until the measuring. The real test is three owners, in sprint 8.
- **An import with mistakes spoils real records.** First look, then save, all or nothing.

## Out of scope for this sprint

The demo clock and tasks for people (Question 6); GST and other taxes; sending anything to a client; reading emails or
WhatsApp; monthly fees and appointments; late fees; pausing a job because of an unpaid bill; importing goods, stock or
suppliers; changing the departments of a company that exists; sub-companies (D62), choosing the AI on the dashboard (D57)
and HR (D59).

**Proposals, not planned:** Kabir asks after a quote that nobody answered; a higher price for rush work (research card A8);
fee schedules for classes (owner O3); importing a price list.
