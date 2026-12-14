# Sprint 7 report: a service business runs a process of its own

**Sprint:** 7 of 10 (design week 9), 2026-12-13 and 14. Board: [sprints/sprint-07.md](../sprints/sprint-07.md).
**Goal:** a business that sells its work, not goods, runs a whole process: enquiry, quote from the owner's price list,
approval, invoice, reminder.
**Checkpoint:** a second, different business runs a process. **Met,** in the tests, in CI and in the browser on Mohit's
machine with a real model.

## Result in one paragraph

All 23 tasks are done and nothing was cut. A marketing agency described in plain words gets a new AI employee, **Kabir, Sales
Manager**, and a new page, **Clients**. The owner pastes what a client wrote. Kabir picks the lines from the price list and
writes the letter, Rohan looks at what the client still owes, Aditi puts it together, and the quote waits for the owner in
**Needs you**. After the client's yes, the invoice for the first part is prepared at once. Who pays late gets a reminder that
names the invoice. A real company can now bring in its customers and unpaid bills, and its owner can allow Claude or say no.

## The checkpoint

In the browser, with Claude Haiku 5.5, web, worker and beat running, in a new sample company "Paper Boat Design".

| The owner did | What happened |
| --- | --- |
| Described a design studio | The questions came after 6 seconds. The company has Kabir |
| Filled it with made-up records | A reminder for a late invoice waited 2 seconds later |
| Pasted three enquiries and prepared all three quotes at once | None was mixed up with another |
| 1. Green Leaf Cafe: logo, website with 7 pages, social media for 3 months, photos, a discount | ₹1,15,000, the sum we had worked out by hand. The card says that photos have no price, and that a discount was asked for |
| 2. Sharma Sweets, in Hindi and English | ₹46,000 |
| 3. Bloom Florist: a printer and the wifi | No quote. "Needs help": nothing of the price list fits |
| **Change:** "only one brochure, and 5 percent less" | ₹35,150 |
| **Change:** "leave out the social media and give them 10 percent less" | ₹54,900 |
| **Approve**, pressed twice quickly, for both | One quote each |
| **The client said yes** | Invoice 6 of ₹18,300 for the first of three parts |
| Approved the reminder, then **Money came in** | One payment, with the number of the invoice |

A quote takes about 5 seconds, a change about 12. The check of all records agreed afterwards.

The import, the agreement for Claude and the way without AI were tried on `businessos_test` with made-up customers, on a
laptop and a phone width.

## Measured: is the small model good enough?

We agreed the bars before the measuring (D72). Each check ran twice, with the texts that were kept aside until then.

| Check | Needed | Run 1 | Run 2 |
| --- | --- | --- | --- |
| Businesses with every department that must be there | 17 of 20 | **20** | **19** |
| With a wrong department, or a limit missed | 0 | 0 | 0 |
| Enquiries read right | 13 of 15 | **15** | **15** |
| Enquiries with a line nobody asked for | 0 | 0 | 0 |

**So Claude Haiku 5.5 stays (D76).** Read these numbers with care: I wrote the test texts myself. Real clients write in ways I
did not think of, and the three owners in sprint 8 are the first real test.

The one missed business is the beauty parlour again, as in sprint 6: "often I notice too late that a shade is finished" was once read as
"keeps no stock". The owner sees that Inventory is missing and can add it.

**The restock was measured again too,** to see that nothing broke. The order was right in all 12 runs. But in 5 of the first 6, the
owner got plain sentences written by code instead of the employee's own: our check did not know that "glass jars" means the
item "Glass jar", and refused true sentences. After the fix, 5 of 6 came in the employee's own words. The check is still
stricter than needed now and then. Then the owner gets the plain sentences, and no amount is ever wrong because of it.

**This sprint's 200 real calls cost 8 cents, about ₹7.** One quote costs less than a tenth of a cent. `.env` still says 100 calls a
day; I used a higher limit only for my own checks, as you allowed (D75).

## What was done

| Area | Done |
| --- | --- |
| Price list, enquiries, quotes, jobs (S7-02 to S7-09) | A second pack, "client work". The model reads and writes; code picks the price, adds up, and checks every number against the client's words |
| Invoices, money, reminders (S7-10 to S7-12) | One invoice for each part, numbered without gaps. Money for the start is held until the job is finished |
| Company Builder (S7-13, S7-14) | Kabir exists only where there are projects for clients. Made-up records for such a business |
| Real companies (S7-15, S7-16) | Import from Excel, Google Sheets or a CSV file, shown before it is saved. The agreement for Claude, off at the start |
| Screens (S7-17 to S7-19) | **Clients**, the cards for quote and invoice, import, agreement, **Money came in** |
| Checks and delivery (S7-20, S7-21) | 1560 backend and 305 frontend tests (1241 and 270 after sprint 6). CI plays the whole story through the production server and fails if a second quote or invoice appears |

## Not done, or worth knowing

- **The app sends nothing.** The owner copies the letter and sends it himself, and tells the app when the client said yes.
- **The invoice is not a GST invoice,** and the app calculates no tax. The card says so.
- **Guesses that no owner has confirmed:** two parts up to ₹50,000 and three above, and 15 days for a quote. They stand in a
  settings file. This is a good question for the three owners.
- **A number that is not written counts as 1,** and the card says so. Please look at the quantities before you approve.
- **Only "Projects for clients".** Monthly fees (dance school) and appointments (clinic) work differently and come later.
- **No demo clock and no tasks for people** (D71), as agreed.
- **My reading of Anthropic's terms is not legal advice** (D68). In a real company, a name that stands inside an enquiry can
  still reach Claude. The page says that before the owner agrees.
- **An import cannot be undone with one button.** It shows everything before it saves.

## Problems found and fixed

- **"Half a year" of social media became 1 month** (real model). The question is clearer now, and code checks a time against the
  unit of the price.
- **The letter spoke about what is not in the quote,** for example "please tell us if you need two" (real model). Now it speaks
  only about the work in the quote, and code checks that. Five more real letters were fine.
- **"Needs help" did not say whose enquiry it was** when several were in work (browser). Now the client's name is in the title.
- **True sentences about stock and money were refused** (real model, see the measuring). This was there before this sprint.
  The employee also no longer writes to the owner about its own corrections.
- **Two clicks on the same lines counted twice** when the owner chose them himself (browser test). Now once.
- **The import named only the first mistake of a line.** Now it names all.
- **One older test failed between midnight and 5:30** in India, because it compared two time zones. CI was red once for this
  (`05dad63`). Fixed in the next commit.

## Retro

**Went well.** The whole chain ran through the API before any screen was built, so the screens had nothing left to discover.
The example worked out by hand on the board became a test and a check in CI, and the real model gave the same sum.

**Slowed us down.** The full backend tests take 6 to 9 minutes on this laptop, after 4 to 5 in sprint 6.

**Not measured.** Mohit's own hours this sprint. Please note them roughly.

## Sprint 8 preview: the app goes on the internet, and three owners try it (design week 10)

**Checkpoint (roadmap):** the full demo works once, now on the real address.

| Area | Expected work |
| --- | --- |
| Deploy, first | Docker on the laptop, then Railway with web, worker, beat, PostgreSQL and Redis. Steps: [infra/deploy.md](../../infra/deploy.md) |
| Before strangers can open it | Login, limits and backups looked at again for an app that everybody can reach |
| Three owners try it | They describe their business, look at the company and give it 1 to 5 points. At least one test in Hindi |
| Trust levels | The owner lets an employee do a little more without asking. It never goes up by itself |
| Voice, process lens, performance | If there is time. The roadmap cuts trust levels first, then performance, voice and process lens |

**To settle at sprint 8 planning:**

1. **What comes first after the deploy?** Two of three interviews were mostly in Hindi, and one owner cannot use a computer.
   Recommendation: speaking instead of typing first, then trust levels. This turns around the order of cuts in the roadmap.
2. **Do the three owners use their real records?** Recommendation: no. They describe their real business as a sample with
   made-up records. Real customers come only when backups and login have been proven.
3. **Who gets a login?** Today only we can create one. Recommendation: keep it so, one for each tester.

## What Mohit prepares for the deploy

| What | Details | By when |
| --- | --- | --- |
| **Docker Desktop** | Install it and start it once. Windows 11 Home is fine, and WSL 2 is already here. It is [free for personal use and small businesses](https://docs.docker.com/subscription-billing/desktop-license/). It [asks for 8 GB of memory](https://docs.docker.com/desktop/setup/install/windows-install/), which is all this laptop has, so it will be slow. If it is too slow, we leave it out: CI already builds and runs the same image | Before sprint 8 |
| **Railway account** | Sign in with GitHub and choose the [Hobby plan](https://docs.railway.com/pricing/plans): $5 a month, which includes $5 of use. Above that you pay for use; memory costs $10 for each GB a month. With five services I expect $5 to $15 a month. That is a guess, and we measure it in the first days. Set a spending limit | Before sprint 8 |
| **Access to the repository** | Let Railway read `Business_OS` when it asks | Same day |
| **A second Claude key, only for the server** | Make it in the Claude Console with a small monthly limit. You paste it into Railway yourself; do not send it to me | On the day of the deploy |
| **Three owners** | Best are kinds we have not talked to: a tailor or boutique, a photographer, a chemist, a gym, a CA. 45 minutes each, one of them in Hindi | Ask now, it takes longest |

The two secrets and all other settings I prepare with you on that day. No domain name is needed: Railway gives one.

## For Mohit

The app is running on your machine: <http://localhost:5173>, with your usual login.

1. **Ask for a quote.** Choose "Paper Boat Design", open **Clients** and paste an enquiry as a real client would write it, also in
   Hindi. Is every line right? Would you send the letter?
2. **Change it with a sentence,** for example "10 percent less, and leave out the logo".
3. **Say yes for the client** and look at the invoice. Are half and half, or three parts, what owners really do?
4. **Read the page where an owner allows Claude.** Would an owner understand it, and is "No" as easy as "Yes"?
5. **Answer the restock** in "Kumudini Candle Studio". It has waited for you since the evening of 13 December. I did not touch it.
6. **Merge `sprint-07` into `main`** when you are satisfied, then start sprint 8 in a new chat with the prompt below.

## Prompt for sprint 8

```text
Start sprint 8 (Deploy, polish and a test with three owners) of BusinessOS. Work like a scrum master, as you did in
sprints 1 to 7.

Repo: C:\vscoding\Business_OS\Business_OS. First check that sprint-07 is merged into main. If it is, create the
branch sprint-08 from main. If it is not, stop and tell me.

Read first: AGENTS.md, plan/README.md, plan/conventions.md, plan/decisions.md, plan/reports/sprint-07-report.md,
plan/roadmap.md, plan/research/sprint-briefs/sprint-08.md, infra/deploy.md, and the parts of plan/design-v3.md about
trust levels, voice, the process lens, the realism check and security.

Goal: the app runs on the internet, and three business owners can try it there with a sample of their own business.
Checkpoint: the full demo works once on the real address.

Steps:
1. Write the board plan/sprints/sprint-08.md with tasks, acceptance checks, what to cut first, and your questions
   with a recommendation for each. Settle the three points at the end of the sprint 7 report. Check first what is ready:
   Docker, the Railway account, the three owners. Wait for my agreement.
2. Start with the deploy: first the production image on my machine (if Docker runs well enough), then Railway. Tell me
   exactly what I must click or paste myself, and do everything else. Ask me before anything that costs money.
3. Build the rest with tests. Run everything yourself (database, Redis in WSL, backend, frontend, worker, beat) and
   check it in the browser, on my machine and on the real address.
4. Commit and push after each finished part, only when all checks pass, and check that CI is green. Do not merge into
   main; I do that.
5. Prepare the test with the three owners: what they do, what we ask (the questions in the brief), in English and
   Hindi, and a page to note the answers. Names and recordings never go into the repo.
6. At the end write plan/reports/sprint-08-report.md with the sprint 9 preview, tell me what to review, and give me
   the prompt for sprint 9. Before sprint 9 we talk about the layout of every screen (D44), the owner choosing the AI on
   the dashboard (D57) and sub-companies (D62): prepare a short list for that talk.

Rules:
- The owner talks to the CEO or another top post, not to the employees below (D43).
- Models: the cheapest Claude model with little thinking does the daily work; .env already chooses it (D56, D76). Gemini's
  small model is the free choice (routes.json). Build with the stand-in model, and use Claude only when a real answer
  is needed. Tell me before you use a more expensive model, and what it will cost. I have 25 dollars of credit (D55).
- .env keeps 100 model calls a day for daily work. For your own measuring with the cheapest model you may use more (D75).
  The limits on cost stay. Ask me which limits the server gets.
- The model only reads, chooses from lists and writes sentences. Code calculates every amount and date, and decides what
  an employee may do (D31, D46, D58).
- Names of departments are fixed (D60). An AI employee only exists if it can really work (D59).
- A trust level never goes up by itself; only the owner changes it.
- Not part of this sprint: sub-companies (D62), the owner choosing the AI on the dashboard (D57), HR, new packs.
- The layout of the screens is not settled (D44). Follow the existing style and keep new screens simple.
- Billing at Google stays off. Gemini gets sample companies only. Claude gets a real company only after its owner agreed in
  the app (D68).
- Secrets: never print, log or commit the keys or the settings of the server. I paste keys into Railway myself. Model
  names go in configuration, never in code.
- Automated tests and CI never call a real model.
- Research findings are proposals, not requirements (D16). Record new decisions in plan/decisions.md.
- No real money, orders or messages leave the app.
- The repo is public. Never commit the audio, the transcripts or .env.
- Do not touch the databases Business_OS and mentoring_db, or the companies "Mohit kumar" and "xtream software". Use
  businessos, businessos_test and sample companies only.
- Use simple words with me.
```
