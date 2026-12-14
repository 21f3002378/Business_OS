# What the owners found

**For:** the talk before sprint 9. **Rules:** no names, only what we learned (D83). Everything here is a proposal (D16); Mohit
decides in the [talk](../../talks/before-sprint-9.md). Hours are guesses.

| Owner | Test | Realism, 1 to 5 |
| --- | --- | --- |
| 1: art, craft and candles | 2026-12-14, built a company and filled it with made-up records. Later prepared a restock; the card still waits for an answer | **3** |
| 2: IT service, starting up | 2026-12-14, built a company with seven people and filled it with made-up records. Approved a reminder, asked for a money report, approved two quotes | **4** |
| 3: not started yet | Not yet | |

## Owner 1

Found the app helpful, will look again after the next improvement. Answered in English first, then in Hindi, because reading
English works and understanding sometimes does not. Besides the talk, Owner 1 gave us the code of an own small app that was
made for this business. We read it and changed nothing.

| What Owner 1 said | What we checked | Proposal | Hours |
| --- | --- | --- | --- |
| **"Noting everything down, like wax" is the basic need, and the app does not solve it** | **True, and our biggest gap.** An owner cannot write down a purchase, what was used, what was made, or a sale. The page Stock only shows. Only made-up records use these functions; they exist and are tested, but no screen reaches them | **Sprint 9, first.** "Write it down": bought, made, used or wasted, sold, with a correction that leaves a trace. By form, or by speaking one sentence that is checked before it is saved | 14 |
| **I can see the CEO and cannot tell her my problem** | The same as Mohit's review, without being asked | Sprint 9: the conversation | 15 |
| **I cannot see what each employee does** | The same as Mohit's review | Sprint 9: the rooms | 13 |
| **No dashboard from the Inventory Manager** | Stock and Money exist as lists; the reports stand inside tasks | Put the numbers of each employee into the room | in the rooms |
| **What should I do next? Which candles now? Which events come? How do I sell what is stuck?** | Sales, stock and recipes are there. Nothing shows best sellers, slow goods or what a product earns. No calendar of festivals | Best sellers, slow stock and earnings for each product: code calculates, the CEO explains. Festivals need a list that the owner confirms | 8, festivals later |
| **Attendance of my helper** | People stand in the chart, nothing else. Mohit's idea of HR needs the same records (D59) | Present, absent, half day, for each person. Small, and the first step to HR | 6 |
| **A tech department: the CEO hires AI designers and developers who build and host an app for me** | An AI employee exists only if it can really work (D59). Writing and running software safely is another product | Not now. The need behind it is an app that fits the business, so first build what the own app has | open |

**After the restock.** Owner 1 liked the card, and liked to see how the employees talk to each other while they work on it. So the
rooms have a base that works. Three more wishes:

| What Owner 1 said | What is there now | Proposal | Hours |
| --- | --- | --- | --- |
| **An employee talks to the seller, negotiates and buys when stock gets low** | The plan compares the known prices. It is written as an order in the app; nothing is sent | Step 1: the employee writes the message to the seller, and the owner copies and sends it, as with reminders. Step 2: the owner pastes the answer, code compares the prices. Step 3, sending by itself, needs a decision: no message leaves the app today | 6 for steps 1 and 2 |
| **An employee pays** | Never. No real money leaves the app | Stay with it. The owner pays, and one tap writes it down | in "Write it down" |
| **Data comes in by itself, later also from an own website where customers buy** | Import from a table only | Later. The owner is still designing products and wants the website only when one sells well | open |

The business is small, so the app must save time before it costs money.

### What the own app of Owner 1 has and ours does not

Forms for purchases with shipping and tax shared over the items; a batch that takes its materials from the recipe; use and waste;
sales by channel (Instagram, exhibition, marketplaces); undo with a reason; reading a photo of a bill; a chart of sales for 30
days. In the copy we got, no purchase, batch or sale is written down. **So a form alone may not be enough: writing it down must
take seconds.** To ask: why was it not used?

### Small things we saw

- The job of a helper stands in the chart as a whole sentence that stops in the middle of a word. The Company Builder cuts a job at a
  fixed length.

### The answers of Owner 1

**Realism: 3 of 5.** The bar was 4 on average (D84). It looks like a company, and the split into departments is right: "that is how it
should be". But today the owner does almost everything alone. One family member looks after social media and a listing on a
marketplace, without orders so far. Two helpers need to be taught every step and make mistakes when the owner is not there.
**So the chart shows the company the owner wants, not the one that exists.**

**How much may be spent without asking?** Not a fixed amount. "It depends on how much money I have": with ₹50,000 in hand, 20,000
may go; when 30,000 is left, less or nothing, because it may be needed later. The owner wants to set this on the own
dashboard, change it at any time, and set it for each employee, because marketing spends differently. The CEO should decide
where the money goes, and ask the owner in the end.

**Why is nothing written in the own app?** Not for lack of time. It looks good, but it was too much to handle alone: first a
product, then what goes into it, then the recipe, then how much to make. On paper the owner only noted **how much was spent each
day**, not what was used or for what.

### What this changes

| Finding | Proposal | Hours |
| --- | --- | --- |
| **The amount counts for each order, so several small orders can use up the cash** | **"Always keep ₹ ... in hand",** set on the home screen. Nobody goes below it without asking, whatever their own limit is. With 30,000 kept and 50,000 in hand, 20,000 is free, exactly the owner's example. Code calculates it | 5 |
| **An amount for each employee or department** | A budget for each month, shared out by the CEO and confirmed by the owner. After the point above | 6 |
| **Writing down failed because of too many steps** | Start with what the owner already does: **one sentence a day about what was spent.** No product, recipe or set-up is needed first. The app asks one question at most, and the rest comes step by step. This changes "Write it down" above: fewer forms | in the 14 above |
| **The chart shows posts that nobody fills** | Show who really does a post today, also when it is the owner: "You do this now" | 3 |
| **Helpers make mistakes when the owner is away** | Simple steps for a piece of work, written once, for the helper to follow. Belongs to "Tasks for people" (D71) | later |

### Still open

One question to the CEO, and cash and UPI at the end of the day. Owner 1 will look at the next version again.

## Owner 2

Seven friends start an IT firm together: a manager, a scrum master, a front-end and a back-end developer, a code reviewer and tester,
one for new orders, one for finance. Happy with Overview, Decisions and Money for now. Wants to see the next version.

| What Owner 2 said | What we checked | Proposal | Hours |
| --- | --- | --- | --- |
| **I could not give my team their roles during set-up** | True. The description only said that there are seven people, so all seven became "Team member". The job is an empty text to type, not a list, and nothing asks for it | Ask one question: "What do your 7 people do?" Suggest jobs that fit the business, and let the owner type others | 3 |
| **How do seven people get their work from Aditi, and how do they hand it in?** | **They cannot.** A person in the chart is only a name. The app refuses to give work to a person. Tasks for people were left out of sprint 7 (D71) | **Tasks for people:** each has a login and one page "My work"; does it, hands in a link or a note; the one above accepts it or sends it back; all of it is recorded | 14 |
| **Everyone needs a login** | A login for staff exists in the code, and staff see no amounts. Only we can create one | The owner makes a link and sends it. Each uses their own e-mail address; the app makes no mailboxes | 6 |
| **Everybody reports to Aditi. A finance person belongs to Rohan** | True, the Builder puts every person under the CEO | People join their department. The owner chooses who reports to whom | 4 |
| **The team builds software for clients; the app controls it** | After the client's yes, the job is only a list of parts with a button "done" | Aditi proposes tasks for each part, for the right person; the owner confirms. People write the software, not the AI (D59) | 8 |
| **Messages should really be sent: e-mail, chat** | Nothing leaves the app; the owner copies the text | A decision for the talk. E-mail first, each one only after a click. After the deploy | open |
| **A portal for clients, with a chat** | Nothing | Later. First step: a link where a client sees the quote and says yes. Needs an open address | open |
| **Kinds of payments in Money** | A list of all entries | Wait for what Owner 2 says about it next time | open |

### The answers of Owner 2

**Realism: 4 of 5.** The reason matters: "very disorganized, many things were not fixed, which is the case in my own business". So the
4 is also a hint that the app does not make clear how the work runs.

| Question | Answer | What follows |
| --- | --- | --- |
| One question to Aditi | "How did the company do in the last three quarters? Profit, revenue, balance. Present it to me, then we talk about what goes well and what holds us back" | **A report for a quarter, and a talk about it.** Code calculates income, costs, profit, cash and open bills; Aditi presents it. The best first use of the conversation with the CEO. About 8 hours, without a full balance sheet |
| More for Aditi | An AI employee works badly: repair the instructions. Try two versions and see at the end of the day which one is better. HR checks all employees, also people | The owner can mark work as wrong today, but nothing is learned from it. First: "Tell Aditi what was wrong", and she proposes a change of the job. Comparing versions: later |
| More for Aditi | Strategy: invest now or wait a year, buy another business? | Aditi shows the facts and the questions to answer. She does not decide, and says what she does not know |
| How much before the work, in how many parts? | No fixed way. Everything in advance, in parts or monthly, whatever the client wants. The fear: the client says at the end "I do not like it" and pays nothing | **Choose the way of payment for each quote;** today code does it by the amount. Parts with a yes from the client after each one protect against that fear. About 6 hours |
| How long is a quote valid? | **One week** | We guessed 15 days. Make it a setting of the company, 7 to start with |
| When to remind? | **After one week** | We guessed 14 days. The same setting page |

All three numbers are guesses of a business without revenue.

### What we saw in the records

- The first quote (₹12,000) went through in 25 seconds. **Change** was not used in either case.
- Owner 2 then wrote "Can you do 10% less?" as a **new enquiry**. The app found nothing from the price list and said so; the owner picked a
  line by hand, and it became a quote of ₹800. The app did what it should, but the wish has no place: **a client who bargains
  after the quote was sent cannot be answered in the app.** Proposal: "The client wants a change" next to "The client said yes". 4 hours.
- The letter of that quote says "You asked us to lower the price, and we have looked at your request", without a lower price. Such a
  sentence must say yes or no.

## What both owners say, and Mohit too

| Wish | Mohit | Owner 1 | Owner 2 |
| --- | --- | --- | --- |
| Talk to the CEO, tell her a problem, get advice | yes | yes | yes: a report, then a meeting |
| See what each employee does | yes | yes | yes, also for people |
| **Real people take part:** get work, hand it in, attendance | developers with skills | attendance, helpers who need steps | **the main point** |
| An app or website made by the employees | a software company | yes | yes, by real people |
| Messages go out by themselves | | to sellers | to clients |

**"Tasks for people" should move up from sprint 11,** because it was missed by both owners. Sprint 9 cannot hold everything: the
talk has to choose.
