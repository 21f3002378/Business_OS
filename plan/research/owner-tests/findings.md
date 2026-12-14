# What the owners found

**For:** the talk before sprint 9. **Rules:** no names, only what we learned (D83). Everything here is a proposal (D16); Mohit
decides in the [talk](../../talks/before-sprint-9.md). Hours are guesses.

| Owner | Test | Realism, 1 to 5 |
| --- | --- | --- |
| 1: art, craft and candles | 2026-12-14, built a company and filled it with made-up records. Later prepared a restock; the card still waits for an answer | **3** |
| 2: IT service, starting up | 2026-12-14, built a company with seven people and filled it with made-up records. Approved a reminder, asked for a money report, approved two quotes | **4** |
| 3: Mohit, in place of a person who has not started yet | 2026-12-14, no new test: the view after eight sprints, see below | none today (2 to 3 at the review of sprint 8) |

**The average of the two outside owners is 3.5.** The bar was 4 (D84), so it is not reached.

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

## Owner 3

**Owner 3 is Mohit, who makes this app.** The test was planned with a person who has not started a business. Mohit has followed every
step, so this is the view of the maker, not of somebody new. The login for Owner 3 was not used and no new points were given; the
last ones are the 2 to 3 of 5 from the review of sprint 8. **Nobody who has never seen the app and has not started yet has tried it.**

Good: the set-up, because clicking explains it; Money; the sample company as a start.

| What Mohit said | What we checked | Proposal | Hours |
| --- | --- | --- | --- |
| **Chat with the CEO, as with an agent.** A window opens and you write | The same wish as Owner 1 and 2 | The conversation, see the [talk](../../talks/before-sprint-9.md), part 5 | 15 |
| **Overview has no analysis.** Each kind of business needs its own numbers | Each template already lists its own key numbers, but there are only a few, without a trend or a comparison | Numbers that fit the business, with a trend: best sellers and slow stock for a maker; quotes won, open jobs and late payers for a service firm. Code calculates. The same numbers feed the report for a quarter (Owner 2) and best sellers (Owner 1), so build them once | 16 for all three |
| **An analyst for a department, or for the whole company** | No such job. The records are there, so this employee could really work (D59) | One job "Analyst": reads the numbers of one department or of all, says what changed and what to look at. After the numbers | 10 |
| **Employees like plugins:** take one finance person out, put another one in; the CEO allows more employees below them | Half of it exists. Jobs are files, a department is a pack, and hiring works with one sentence and a practice run | A page with the jobs that are ready, "Add" and "Replace". The new one takes over the open work. The CEO proposes, the owner confirms | 8 |
| **A desk for each employee: a folder with a limit, such as 1 GB** | The app stores no files at all | First the room (what they do, what waits, what is done). Then files in it, with a limit that is a setting. Texts are tiny, so start far below 1 GB, because storage on a server costs money | room 8, files 10 |
| **Employees talk to each other** | Handovers are saved, and hidden in the task | Show them in the room | 5 |
| **The questions of the set-up could be better** | Owner 2 missed the question about roles | To ask: which questions? | open |
| **The employees build an app for the business,** hosted somewhere else, with its own dashboard and the clients in it | Nothing. Writing, testing and hosting software safely is another product | Not before the competition. See below | open |
| **98 to 99 % right, and what is said is done.** Then an IT firm would move here | Amounts and dates are calculated by code. How often the AI part is right was only measured on small sets of examples | Make it a number that we measure, see below | in the hardening |

### The app of the business, and this app

Mohit's question: if a business has its own app, what happens here, and how do both fit together? Mohit's own answer was a connection
between them. Proposal, in three steps:

1. **This app is the office behind the shop.** Money, stock, employees, approvals and the CEO stay here. Mohit agrees for Money.
2. **A door for other apps.** A website or an app of the business sends its sales, clients and questions here, and they show up like any
   others. It does not matter who built that app. The first small piece: a link where a client sees the quote and says yes.
   Needs an open address, so after the deploy.
3. **Employees who build that app:** only after the competition, and as a project of its own.

### 98 percent

- The promise only counts for a fixed list of jobs. Each new kind of work makes it harder to keep, so **few jobs, done right**.
- Measure it: about 100 pieces of work with a known right result, over several kinds of business. Counted as wrong: something else was done,
  something was left out, or something was invented. Asking back when a thing is unclear is not a mistake.
- Even 98 of 100 only says "probably between 93 and 99 percent". So do not write "99 %" on a slide before it is measured.
- The owner should see it too: for each employee, how much work was marked right and wrong. The marks exist already.

## What all three say

| Wish | Mohit (Owner 3) | Owner 1 | Owner 2 |
| --- | --- | --- | --- |
| Talk to the CEO, tell her a problem, get advice | yes | yes | yes: a report, then a meeting |
| See what each employee does | yes | yes | yes, also for people |
| **Real people take part:** get work, hand it in, attendance | developers with skills | attendance, helpers who need steps | **the main point** |
| Numbers that help to decide | for each kind of business | best sellers, slow stock | report for a quarter |
| An app or website made by the employees | yes, connected with this one | yes | yes, by real people |
| Messages go out by themselves | | to sellers | to clients |

**"Tasks for people" moves up,** because it was missed by both owners. One sprint cannot hold everything. Which sprint each point went to stands in the
[backlog](../../backlog.md), and the order in the [roadmap](../../roadmap.md). Sprint numbers on this page are older than that plan.
