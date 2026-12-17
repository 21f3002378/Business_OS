# The full demo, minute by minute

**For:** Mohit, on his laptop, in front of judges or owners. **Length:** the core (parts 1 to 5) about 10 minutes; parts 2b to 2g and 6 are added when there is time. Questions not counted. Start from a fresh state with `flask --app wsgi demo-fresh EMAIL` (sprint 21).
**State:** part 2f (sprint 14) was played five times in a row on 2026-12-15 through the API with the stand-in model (`tests/test_demo_group2.py`, 0.5 to 1.5 s a play); by hand with the real model it waits for the AI as in the table. Every step before it was played on 2026-12-14 with the real model (Claude Haiku), in Microsoft Edge. On 2026-12-15 the
page names were changed to the new ones of sprint 9 and parts 1, 2, 3 (partly) and 5 were played again. "Waits" is the
time the app needed that day. This is the checkpoint of sprint 8; on 2026-12-15 part 2b (talk to Aditi) was added and played with the real model. [Sprint 14](sprints/sprint-14.md) must play it five times in a row (design-v3 §14). Every sprint before it
brings this page up to date.

## Before you start (10 minutes)

| Check | Good |
| --- | --- |
| Redis, web server, worker, the second worker for talk, beat and the frontend run (README, steps 2 to 7) | http://127.0.0.1:5000/api/v1/health says `ok` three times |
| `flask --app wsgi check-models` | The model answers |
| Calls left today | At least 60. The demo needs about 30; the limit is 300 a day |
| A login that has **no company** | The page "Set up your company" |
| A second company is ready, for part 4 | See below |
| Edge, zoom 110 %, other windows closed, notifications off, internet and charger | |

**The second company, made before the demo (1 minute):** log in with another login, describe *"We are three people and build
websites for small companies. They write to us what they need, we tell them a price, and when they say yes we do the work and
send the bill."* Say **No** to stock and suppliers. Name it "Bluebell Web". On **Clients**, write two prices: *Website page,
page, 4000* and *Support, month, 3000*. Keep it open in a second Edge window (InPrivate, because it is another login).

## The demo

| Minute | You do | You say | Waits |
| --- | --- | --- | --- |
| 0:00 | Nothing yet | "Small owners do everything alone: buying, bills, reminders. BusinessOS gives them a company with AI employees. The owner only decides." | |
| **1. From words to a company** | | | |
| 0:30 | Press **Speak**, or paste text A, then **Show me my company** | "I describe my business like I would to a friend, in Hindi or English." | 7 s |
| 1:15 | Answer the open questions | "It does not guess. What the text does not say, it asks." | 1 s |
| 1:45 | Show the departments and the reasons. Type "Deepa Candles", **Create my company** | "Every department has a reason from my own words. Nothing existed until I said yes." | 1 s |
| 2:15 | **Fill it with made-up records** | "These numbers are made up. So we can see it work." | up to 20 s |
| **2. The team works** | | | |
| 2:30 | In the **Office**, press **Chart**, then **Restock** next to "Show how this goes" | "Four employees, four steps. Aditi, the CEO, brings it to me." | |
| 2:50 | Press **Rooms**, then **Aditi**, then **Prepare a restock**, and watch the office | "You see live who gave the work to whom." | 10 s |
| 3:10 | **Show the conversation** on the small card | "They asked each other. These are their answers, word for word." | |
| 3:30 | **Home**, the card of the restock | "One request: what to buy, where, why, and what cash is left. Code calculates every number. The AI only writes the sentences." | |
| 3:55 | Press **Listen in English** or **Hindi** for a few seconds | "For owners who do not like to read." | |
| 4:10 | **Change**, "half the wax", **Send the change** | "I talk to it. The old request is closed, a new one comes." | 13 s |
| 4:40 | Read the new card, **Approve** | "Only now something is written down. The app never sends or pays anything." | 1 s |
| **2b. Talk to Aditi** | | | |
| 5:00 | Press **Ask Aditi** (the middle button on a phone) and then the ready question "What should I do next?" | "I ask her like a person. These questions need no AI at all." | 1 s |
| 5:15 | Write: "How much cash do we have right now?" | "She looked at the money, and says so under the answer." | 5 s |
| 5:35 | Write in Hindi: "ग्राहकों से कितना पैसा लेना है?", then in Hinglish: "Abhi stock mein kya khatam ho raha hai?" | "Hindi, English or in between: she answers the way I wrote." | 5 s each |
| 5:55 | Under the stock answer press **Prepare a restock** | "She only offers. Work starts when I press: now Isha, Neha and Rohan do their parts." | |
| 6:10 | Press **Check it: Money** under an answer | "Every number can be checked on its page. If she is not sure, she says that she is not sure." | |
| **2c. Write it down** (adds about 1 minute: every time after this is 1 minute later) | | | |
| 6:15 | On **Home**, in the box "Ask, or write down what happened", write: "Paid 2,000 for rent yesterday" | "I do not fill in forms. I say what happened." | 1 s |
| 6:30 | Read the card, then press **Save**, then **Undo** with a reason | "She says it back first. Nothing is saved before I press. And I can take it back, nothing is deleted." | |
| 6:45 | Write in Hinglish: "bijli bill 1800 bhara aur Arun se 2500 mile" | "Two things in one sentence: two lines on one card." | 6 s |
| 7:00 | Press **Fill in a form instead**, **Sold**, three boxes, **Check** | "The same card also without any AI." | |
| **2d. Real people** (adds about 2 minutes: every time after this is 2 minutes later) | | | |
| 7:15 | **Control**, **This company**, **People**: add "Dev", job "Designer", **Make a link to join**, copy it | "A person gets a login only through a link that I give them. The app sends nothing." | 1 s |
| 7:30 | In a private window open the link, write an e-mail and a password, **Join** | "The link works once, for seven days. Only its scrambled form is saved." | 1 s |
| 7:50 | Back as the owner: **Give work** "New logo" to Dev. As Dev: **My work**, **Start**, **Hand in** | "The work of a person never goes to an AI. Dev has no money page, no phone numbers." | |
| 8:10 | As the owner or Dev's boss: **Send back** with a few words, then Dev hands in again, **Accept** | "Somebody above checks it. Nobody accepts their own work." | |
| 8:30 | **Office**: Dev's desk says "1 handed in"; then **Take the login away** and press reload in the private window | "The login is gone at once. The work keeps Dev's name." | |
| **2e. Credits** (adds about 2 minutes: every time after this is 2 minutes later) | | | |
| 8:50 | In the control room (`/control-room`, your password, then the code of your phone), **Settings**: switch **Credits are switched on** on | "Credits are off in everyday use. For the demo they are on, so that owners see prices." | 1 s |
| 9:05 | As the owner: look at **Office**, **Isha**: the button says "Prepare a restock · 10 credits". At the top: "100 credits" | "The price stands on the button before the work starts. Looking, approving and writing down are free." | |
| 9:20 | Press it, then **Wallet**: the entry for the work, 90 left. Press **No** on the request | "If I say no, or it fails, the credits come back." | 10 s |
| 9:45 | In the control room, **Owners**: this owner, credits used and left. Press **Paid, add credits** with 50 | "I add what was paid, and write how. The waiting work starts by itself." | |
| **2f. She understands you** (sprint 14; adds about 2 minutes: every time after this is 2 minutes later) | | | |
| 9:50 | In **Ask Aditi** write: "I don't understand what to do here" | "When she does not understand she does not say 'not sure'. She tells me what she can do, and I can press the ready questions." | 1 s |
| 10:05 | Write: "How do I give a person more AI calls a day?" | "How-to questions are answered from a list the app owns. She says that only the administrator does it, and where to ask." | 1 s |
| 10:20 | Write: "add a tester and a code reviewer" | "A sentence is only a card. I can change the names. Nothing is added until I press." | 4 s |
| 10:35 | On the card press **Add 2 people**, then press it again | "Pressing twice adds nobody twice. These are people, not AI employees: an AI employee exists only when it can really work." | 1 s |
| 10:50 | In the control room, **Owners**: write an e-mail under "Make a login" | "I make the login. I send the link. The owner chooses the password, so nobody else knows it. It works once, for 48 hours." | 1 s |
| 11:10 | Under an owner write "+200" for one week in "More for a while" and **Save limit** | "More AI calls for a while, with an end date. Back to normal after it." | 1 s |
| **2g. Your records, your data** (sprint 15; adds about 3 minutes: every time after this is 3 minutes later; needs a real company, not a sample) | | | |
| 11:30 | **Bring in your records** (menu "Import"), tab **Goods**: paste "Name, Unit, Price" with three lines, **Look at it** | "Goods, stock, sellers and prices come in from a table. I see every line first. Nothing is saved yet." | 1 s |
| 11:50 | **Save all of it**, then paste the same table again | "The same table twice gives nothing double." | 1 s |
| 12:05 | Tab **Stock**: "Name, Count" for one good, **Look**, **Save**. Then under "Earlier imports" press **Undo this import** on the stock line | "I can take an import back. It writes the opposite movement; nothing is removed." | 1 s |
| 12:25 | Sell or move some stock of an imported good, then press **Undo this import** on the goods line | "After the goods were used, it says no and tells me which ones. Nothing is removed." | |
| 12:45 | **Control, This company**: **Download everything** (zip of spreadsheets) | "All my data, in files that open in Excel." | |
| 13:00 | Same page: **Speaking and listening**, read the text, **I agree** | "In a real company the sound goes to the maker of my browser, so the app asks first, says where it goes, and I can take it back." | |
| 13:20 | Account menu, **Report a problem**: write two lines, **Send**. In the control room open **Problems** | "I tell the people who run the app. They get the page, the browser and my words, and nothing from my business." | |
| 13:40 | **Not in the demo:** "Delete all my data" (you need the exact name of the company), and the notice on the phone (needs the keys on the server) | | |

| **3. Control** | | | |
| 6:15 | On **Home**, the card of Rohan: **Approve**, **See it again**, then **Copy** one text | "The reminder is ready to send, and nobody is reminded twice." | |
| 6:35 | **Office**, **Aditi**, **Job**, show "What Aditi may do alone" | "Everybody starts with asking. I give more freedom one step at a time, up to an amount, and take it back with one click." | |
| **4. Another business, the same app** | Change to the second window | | |
| 7:05 | **Clients**, **New enquiry**: client "Green Leaf Cafe", text B, save, **Prepare a quote** | "Not a shop: a service firm. Nothing is hard-coded for candles." | 6 s |
| 7:35 | **Home**, the quote | "It found the old laptop, has no price for it, and says so. It does not give a discount alone either." | |
| 8:00 | **Change**, "10 percent less", then **Approve** | | 4 s |
| 8:20 | **Office**, **Rohan**, **Job**, "Give an invoice to a client": **Do it and tell me**, **Yes, from now on** | "Rohan may now write invoices alone." | |
| 8:40 | **Clients**, **The client said yes**. Then **Home** | "Done without asking me, and I am told. I press: I have seen this." | 2 s |
| **5. Grow** | Back to the first window | | |
| 9:05 | **Office**, **List**: "I need someone who writes me a money report every Friday" | "I hire with one sentence." | 6 s |
| 9:25 | The card: what they do, may see and never do, and the practice. **Hire** | "A job description, a practice run, and probation. The new one asks before every change." | 1 s |
| 9:55 | **Office**, **Rooms**: the new employee has a desk | "One sentence at the start. Now a company that works, and the owner decides." | |

| **6. Group 3: your team, chat, Hindi, payments** (sprints 16 to 20; adds about 4 minutes; start with `flask --app wsgi demo-fresh EMAIL`) | | | |
| 10:00 | New company: say what the business is. On the plan, tick which posts are AI, leave the CEO as AI | "Only the CEO is a must. I choose my team. Nothing exists before I say yes." | |
| 10:30 | **Office**, an employee, **Job**: add one duty of your own in the job card, save | "The job card is mine to change. Her list of what she may never do stays." | |
| 10:50 | **Team**: pick the model level of one employee ("light", "normal", "strong") and read the price on it | "I choose how strong the AI is, per employee, and I see the price first." | |
| 11:10 | Open the software firm sample (Pixel Forge Software): **Clients**, an enquiry, **How will the client pay?** "Before the work" or "In parts", **Prepare a quote** | "The way of payment is on the quote. The numbers come from code." | 6 s |
| 11:40 | After the client said yes, mark a part done, press **The client said yes to this part** | "The next part cannot start before the client said yes to the one before." | |
| 12:00 | **Chat**: open the room of the job. Write "@CEO what is open?" | "A room for the company, each department and each job. People and AI employees in one place. A message never approves anything." | 5 s |
| 12:30 | In the chat give work to a person, and to an AI employee | "A line with a record behind it, nothing else." | |
| 12:50 | Account menu: **Language**, **Hindi** (हिन्दी). Open **Home**, **My work**, and write "Paid 2,000 for rent yesterday" | "The daily pages and the card that says it back are in Hindi. Amounts and dates are the same." | 1 s |
| 13:20 | **Clients**: "Bills each month": pause one | "A bill that repeats each month is prepared on its day. I say yes to each one." | |
| 13:40 | **Money**: **Money came in**, choose UPI | "How the money came: cash, bank, UPI, card." | |
| 14:00 | Control room (`/control-room`): **Companies** and **Models** | "I see every company by name and kind, never its records; and each model with its price and its use." | |

**Text A:** I make scented candles at home and sell them on Instagram and at weekend markets. My sister helps me pour them. I buy
soy wax, glass jars and fragrance from three suppliers, and I often run out of wax. Some customers pay me weeks later. I write
everything in a notebook.

**Text B:** Hi, we run a small cafe and need a website with 5 pages, and 3 months of support. Can you also repair our old laptop?
A small discount would be nice.

## Extra, if there is time (group 4)

Not part of the timed demo. Each takes about a minute; try them once before showing them.

- **The catalog:** Control, Team. "You choose who works for you, and you see what each may do and costs before you add it."
- **A desk:** Office, list, "Open the desk". "Everything this employee did, from the records."
- **A list:** Control, Lists (needs the Tool maker in the team). "Say what you want to keep track of; the AI proposes it, you approve it."
- **A file:** Control, Files. Add a return rule, switch on "The AI may read this", ask Aditi. "She answers from your own paper and names it."
- **The cost:** Control, Use. "This is what the AI did for you this month."

## At the end: three money questions (D160)

Ask each owner, in their own words, and write the answers down on the owner's card (Owner 1, 2, 3; no names in the repo):

1. What would you pay for this each month, if it did what you saw today?
2. What would you stop paying for, or doing yourself, because of it?
3. Which three jobs matter most to you, so that we make those good first?

Do not suggest a price. Only listen and write.

## If something goes wrong

| What | Do |
| --- | --- |
| The answer takes longer than 30 seconds | Go on with the next part, come back later. The card comes by itself |
| "The AI service is busy" or no internet | Show a company that is ready. The numbers and records need no AI |
| **Speak** hears nothing | Paste the text. Do not try twice |
| A card looks different from this page | Amounts can differ, because the made-up records differ. The steps are the same |
| The limit of calls is reached | The task says so and waits. Use the ready company |

## Plan B (written down in sprint 21)

| What fails | What you do | What the app does (and where it is tested) |
| --- | --- | --- |
| **No internet / the AI does not answer** | Say so, show a ready company. Start the server with `MODEL_ROUTES_FILE=fake_routes.json` to play the whole script with the stand-in models | Work goes on in plain words; nothing is sent to a service that is not allowed (`test_agreement.py`, "without it nothing is sent and the work is done in plain words") |
| **Worker or Redis stops** | The control room, **Everything**, says in red what does not run. Start the worker again (README step 6); the waiting work starts by itself | `test_admin.py`, "a worker that is off shows red and a tick makes it green" |
| **A page is slow or empty** | Reload once; then go to the ready company | |
| **The phone width looks wrong** | Use the laptop | |

Not yet tried by hand on a stage, only by tests: please try each row once before a real show.

## What we saw when playing it

- **Approve the reminder of Rohan before you hire.** If you hire somebody for reminders too, both want to remind the same
  customer. So the demo hires for a money report.
- A request for one hire says it honestly when an employee already does that work. Do not be surprised by that line.
- Rohan's invoice said "Rohan asks you" although he had done it alone. Repaired the same day.
- **Talk to Aditi:** the first question of a day can take 10 to 15 seconds, the next ones 4 to 8. Ask "Delete this talk" afterwards if
  others will use the same login. A question that is not answered after five minutes is dropped, and the next one works.
- **If a number is wrong she says "I am not sure."** The code compares every number with the records and tries once more. That is
  the check working, not a fault.
- She cannot do work that nobody in the company does (for example reminders in a company without Finance). She offers **Hire
  somebody** then.
