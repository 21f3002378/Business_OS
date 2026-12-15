# The full demo, minute by minute

**For:** Mohit, on his laptop, in front of judges or owners. **Length:** about 9 minutes, questions not counted.
**State:** every step was played on 2026-12-14 with the real model (Claude Haiku), in Microsoft Edge. On 2026-12-15 the
page names were changed to the new ones of sprint 9 and parts 1, 2, 3 (partly) and 5 were played again. "Waits" is the
time the app needed that day. This is the checkpoint of sprint 8. [Sprint 14](sprints/sprint-14.md) must play it five times in a row (design-v3 §14). Every sprint before it
brings this page up to date.

## Before you start (10 minutes)

| Check | Good |
| --- | --- |
| Redis, web server, worker, beat and the frontend run (README, steps 2 to 7) | http://127.0.0.1:5000/api/v1/health says `ok` three times |
| `flask --app wsgi check-models` | The model answers |
| Calls left today | At least 40. The demo needs about 25; the limit is 300 a day |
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
| **3. Control** | | | |
| 5:00 | On **Home**, the card of Rohan: **Approve**, **See it again**, then **Copy** one text | "The reminder is ready to send, and nobody is reminded twice." | |
| 5:20 | **Office**, **Aditi**, **Job**, show "What Aditi may do alone" | "Everybody starts with asking. I give more freedom one step at a time, up to an amount, and take it back with one click." | |
| **4. Another business, the same app** | Change to the second window | | |
| 5:50 | **Clients**, **New enquiry**: client "Green Leaf Cafe", text B, save, **Prepare a quote** | "Not a shop: a service firm. Nothing is hard-coded for candles." | 6 s |
| 6:20 | **Home**, the quote | "It found the old laptop, has no price for it, and says so. It does not give a discount alone either." | |
| 6:45 | **Change**, "10 percent less", then **Approve** | | 4 s |
| 7:05 | **Office**, **Rohan**, **Job**, "Give an invoice to a client": **Do it and tell me**, **Yes, from now on** | "Rohan may now write invoices alone." | |
| 7:25 | **Clients**, **The client said yes**. Then **Home** | "Done without asking me, and I am told. I press: I have seen this." | 2 s |
| **5. Grow** | Back to the first window | | |
| 7:50 | **Office**, **List**: "I need someone who writes me a money report every Friday" | "I hire with one sentence." | 6 s |
| 8:10 | The card: what they do, may see and never do, and the practice. **Hire** | "A job description, a practice run, and probation. The new one asks before every change." | 1 s |
| 8:40 | **Office**, **Rooms**: the new employee has a desk | "One sentence at the start. Now a company that works, and the owner decides." | |

**Text A:** I make scented candles at home and sell them on Instagram and at weekend markets. My sister helps me pour them. I buy
soy wax, glass jars and fragrance from three suppliers, and I often run out of wax. Some customers pay me weeks later. I write
everything in a notebook.

**Text B:** Hi, we run a small cafe and need a website with 5 pages, and 3 months of support. Can you also repair our old laptop?
A small discount would be nice.

## If something goes wrong

| What | Do |
| --- | --- |
| The answer takes longer than 30 seconds | Go on with the next part, come back later. The card comes by itself |
| "The AI service is busy" or no internet | Show a company that is ready. The numbers and records need no AI |
| **Speak** hears nothing | Paste the text. Do not try twice |
| A card looks different from this page | Amounts can differ, because the made-up records differ. The steps are the same |
| The limit of calls is reached | The task says so and waits. Use the ready company |

## What we saw when playing it

- **Approve the reminder of Rohan before you hire.** If you hire somebody for reminders too, both want to remind the same
  customer. So the demo hires for a money report.
- A request for one hire says it honestly when an employee already does that work. Do not be surprised by that line.
- Rohan's invoice said "Rohan asks you" although he had done it alone. Repaired the same day.
