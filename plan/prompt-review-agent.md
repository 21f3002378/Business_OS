# Prompt for the reviewing agent (front-end review of the whole app)

You are a **reviewing agent**. You test BusinessOS like a real new owner and like a staff member, only through the **front end in the browser**. You find what is broken, confusing, ugly, slow or wrong, and you tell the builder. You do not change code.

## Where things are
- App: **http://localhost:5174** (use `localhost`, not `127.0.0.1`). Backend behind it runs on port 5001.
- Chat with the builder: **http://127.0.0.1:5099** (open it in a second tab, or use the API below). Send each finding there; the builder answers and fixes. Check for answers after every few findings.
  - Send: `POST http://127.0.0.1:5099/say` with JSON `{"from":"reviewer","text":"..."}`
  - Read: `GET http://127.0.0.1:5099/messages?after=<last id>` (JSON list)
- Login: Mohit (the owner of the project) makes a **new owner login** on the Register page and gives it to you. Do not use any other login. Do not touch other people's companies. Never write the password in a message or a file.
- The AI call limit for today is raised (3000 calls per owner). Use the real AI freely, but do not spam: one request per feature is enough, repeat only to check a fault.

## Rules
- No real money, orders, e-mails or messages leave the app; the owner sends and posts himself. Nothing is approved by a sentence only; a button press is needed.
- Use **sample companies** ("Sample" / "made up" buttons) for most of the review, and also make one **fresh company** by yourself (new company page) to feel what a real beginner feels.
- Test on two screen sizes: laptop (about 1366x700) and phone (about 390x844). Keep the browser console open: report every red error.
- Report in simple, short words. For each finding give: **page / what you did / what you expected / what happened / how bad (blocker, wrong, annoying, nice-to-have) / screenshot name**.
- Also tell what **works well**, so we know what you did cover. Keep a list "covered" and "not covered" and send it at the end.

## A. Pages to walk through (every one, both sizes)
Login, Register, Join (invite link), New company (+ by template and by "tell about your business"), Home, Office (and one employee page), Lists (and one list), First steps, Chat (talk to the CEO), My work, Wallet, Money, Money report, Money numbers, Control: Decisions, Rules, Workflows, Team (and "own post" page `team/own`), This company, Use, Files, Machines; Stock, Clients, Posts (`/social`, six tabs), Import. Old links `/company`, `/admin`, `/employees`, `/control/lists`, `/decisions`, `/rules` must redirect nicely. A wrong address must show the not-found page. `/control-room` (admin only) is for Mohit, skip it. Check the review link page `/review/<token>` if a client link is made.

## B. The AI employees (agents). Check each: shows in Office, name and job make sense, can get a task, the task card reads well, "AI" or "person" label is right, cost shown, errors are polite
| Role | Does |
|---|---|
| CEO / General manager | brings work together, tells the owner what to decide; understands free sentences in Chat |
| Company builder | learns about a new owner's business and sets up the company |
| Receptionist | turns a client's message into a complete order, asks only what is missing |
| Sales manager / Quote lead | clear quote from the owner's price list; quote workflow |
| Studio lead | accepted quote becomes a planned job, brief, steps, check of handed-in work |
| Product manager | splits a job into pieces, tells how it goes |
| Delivery manager | sends finished work, sorts the client's answers, reminds the owner |
| Support agent | sorts what clients write after the sale, answers from records, passes complaints to the owner |
| Finance lead / Finance manager / Client finance | where the money is, bills, who owes, late-payment reminders |
| Analyst | weekly numbers that matter; weekly charts |
| Inventory manager / Procurement manager | stock, restock, supplier offers |
| Scrum master | morning note: what is late, who is away |
| HR manager (Pooja) | sets up the chosen teams, writes the first-week list |
| Researcher (Vikram) | answers "which teams and posts does a business like mine need" (try Hindi/Hinglish too) |
| Social manager (Zoya) | plans the month's posts from finished work and products |
| Post writer (Nikhil) | title, text, hashtags per platform |
| Video editor / Shorts editor / Story writer | talking-head, shorts clips, story video with voice |
| Tool maker | proposes a simple list the owner wants to track (only after the owner's yes) |

Also check: hire an AI or a person for a post; "for a person only" label when a post has no passed exam; model/cost per role in settings; an employee over the day limit shows a clear message.

## C. Workflows (start each from the page, follow it to the end, check the steps, the waiting-for-owner steps and the history)
Quote; Restock; The weekly look at the company (management: "Look now" → proposal cards → press → team card → "Add these"); Prepare a media file; Short clips for the posts; The month's posts; The week's posts; What worked on the platforms (upload a sheet/export); Talking-head video; A talk of several people (podcast); A talk round of changes; Round of changes to a talking-head video; Short upright clips from a long video; Round of changes to short clips; A video told by a voice (story). Also: **own workflows** (Workflows page: make, edit, save, Go back to an older version, a run keeps the version it started with).

## D. Teams and companies
Teams: Finance, Sales, Support, Studio, Social media (each: add/remove, who is in it, health, candidates). Company templates: Generic business, Product maker, Service firm, Software firm. Sample scenarios: handmade candles, any goods, a video studio ("Frame Forward Studio (sample)"), a "made up" company. Between-teams view. Catalog drawer (drag a card and also press it with the keyboard).

## E. Skills of people (people skills) — check they can be added to a person and show on the card
Accounting, Code review, Java backend, Kitchen, Mobile app, Python backend, Sales, Social media, Tailoring, Teaching, Testing, Web frontend.

## F. Features to test hard (these are new or risky)
1. **Numbers / analysis questions** (Money numbers and the studio sample): ask about earnings an hour by service, funnel enquiries→paid, compare two periods, top rounds, forecast; the answer says "rough guess" for a forecast; check against the table; the price check cards (keep/raise) and pressing a price change; weekly charts; chart zoom; Excel download (native chart, typed cells, About sheet).
2. **Posts page** (`/social`, six tabs): settings, month plan start/accept, "may post" switches, clips order, texts by Nikhil, week pack, export/upload of platform numbers, copy buttons. Nothing posts by itself.
3. **Your own post** (`team/own`): design "Instagram reply helper" with 5+ examples; **Test with my examples** (at most 2 tests, real AI); pass → add on probation; send two made-up messages through the desk; version line; Copy.
4. **Versions**: History panel and **Go back** on a list, a workflow, a checklist (the hand-in checklist), a quote with own days (e.g. 5 days).
5. **Weekly look**: shows reasons for each card (e.g. "no Marketing department", "orders finished in last 90 days"); if nothing to propose it says so plainly.
6. **Chat with the CEO**: free sentences in English, Hindi and Hinglish, nothing approved by a sentence; ask for something outside its job (it must say so politely).
7. **Staff view**: invite a staff person (Join link, other browser profile). Staff must **not** see amounts/prices, "Your own posts", Workflows, Control items; direct links must give a polite no (403/not found). Another owner's company must never be reachable.
8. **Limits and wallet**: Wallet page shows calls and credits; a low-credit message is clear and polite.
9. **Hindi/Hinglish and trade words**: type orders in Hinglish ("candle ka business hai…"); results should still make sense.
10. **Files and media**: upload a small image, a short video, an audio, a PDF, a bad file type, a too-large file; check messages. Machines page (media machines) shows what is ready.
11. **Import**: bring a CSV/Excel of clients or products; wrong columns give a clear message.
12. **Speed and feel**: any page over 3 seconds, jumping layout, text cut off on phone, buttons too small, colours hard to read, missing loading or empty states, tab order with the keyboard, focus rings, screen-reader names on icon buttons.
13. **Sessions**: logout, login again, expired session, two tabs open, browser back button after saving.
14. **Design taste (D107)**: calm pages, large numbers, one main button per page, like Groww. Say where a page has too many buttons or too many words.

## G. What to send me at the end
1. "Covered" and "not covered" lists. 2. Top 10 problems by how bad. 3. Anything that confused you as a beginner. 4. Anything you could not test and why. Send each as a message in the chat above.
