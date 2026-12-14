# Sprint 9: The office

**Status:** planned on 2026-12-14, **waits for Mohit's yes.** Nothing is built yet.
**Length:** the tasks below add up to about 52 hours, like sprint 7. "What to cut first" says what goes if it is too much.
**Ready by, at the latest:** Friday, 18 December.
**Branch:** `sprint-09`, from `main` after `owner-tests` was merged.
**Goal:** Mohit opens the app, looks at the office and understands what is happening, without reading a report.
**Checkpoint:** Mohit follows a restock in the office from start to end: who asked whom, what they answered, and what waits for a yes. No
other page is opened for it. On a phone the same works with a list.

Before starting, read [start-a-sprint.md](../start-a-sprint.md), the [roadmap](../roadmap.md), the [talk](../talks/before-sprint-9.md), part 1
and 5, [other apps](../research/other-apps.md), part 2, and design-v3 section 11.

## What Mohit said (D90)

1. The panel on the right when you click on Aditi **is good**.
2. A click should **also** open a small section next to the employee that says what is happening.
3. The company should feel like a **space with three dimensions**: zoom in, zoom out, rooms, employees around.
4. **Their chat** should be visible: whom they talk to, and whom they are linked with.

## What the code showed

| Already there | Missing |
| --- | --- |
| The state of every AI employee, live: works, waits for you, waits for a colleague, needs help, free. Who asked whom, and which processes run (`services/live_status.py`) | It is shown as a chart with boxes. No rooms, no zoom |
| Every hand-over is saved as a task of its own, with the time and the result in one plain sentence, for example "Yes, there is enough: after this purchase of ₹7,992, ₹2,57,408 is left" | Nobody can read this as a conversation. The pieces lie in several tasks |
| The panel on the right | It darkens the page, so you cannot click on the next employee while it is open |
| When the next planned work comes, for each employee (`services/profile.py`) | Only visible at the bottom of the profile |
| Seven or eight entries in the menu | On a phone the head fills a quarter of the screen |

**So the conversations can be real.** We only have to put together what is saved. No AI writes anything for it, and it costs nothing.

## What you will see at the end

1. **Three drafts to click**, on the first day. You choose one. Only then something is built.
2. **The office:** each department is a room, each employee has a desk, Aditi sits in the middle. From far away you see which rooms work.
   Zoom in, and you see who does what. Zoom in more, and you see one desk.
3. **A click on an employee:** next to them a small card says what happens now, who asked for it, for whom they wait, what they finished
   last and what comes next. On the right the panel opens as today.
4. **Lines between employees** who work together now. When work goes from one to another, you see it move.
5. **"Show the conversation":** "Aditi: Please check if there is enough money. Rohan: Yes, after this purchase ₹2,57,408 is left."
6. **A menu with five entries:** Home, Office, Money, Stock or Clients, Control. On a phone one button.
7. **Home:** what needs you stands first and large. Empty boxes are one line.

## Questions, with my recommendation

### Question 1. Do you agree with the new plan?

The [roadmap](../roadmap.md) has 13 sprints until the end of February, in four steps. **Recommendation: yes.** Three things in it are new and
need your yes:

| New | Why |
| --- | --- |
| **The app goes online in the middle of January** (sprint 15), not in the last sprint | Four weeks of real use by two owners are worth more than anything I can write on a slide. About $5 to $15 a month, a guess. I ask again before anything costs money |
| **The order of sprints 16 to 19 is decided after the next demo** | The owners will tell us what they miss |
| **One sprint for a page of the business** (sprint 16) | You and Owner 1 want an app or website for the business, and Owner 2 a place where clients see their quotes. This is the safe version: our code makes the page, the AI only writes the texts |

### Question 2. How should the office look?

| Draft | How it looks | Good | Bad |
| --- | --- | --- | --- |
| **A. Tilted rooms** | Rooms seen from above at an angle, like a doll's house. It looks 3D, and it is drawn flat | Text stays sharp. Light for this laptop and for phones. Works with the keyboard | You cannot walk around a room |
| **B. Real 3D** | A real space that you can turn | The biggest "wow" | Heavier, text is harder to read, more work for phones and for people who do not use a mouse |
| **C. Flat map** | Rooms as boxes on a plan | Simplest, fastest | Feels least like a place |

**Recommendation: A.** But you decide with the mouse in your hand, not from this table. Each draft also shows Home, the menu, and the places
for the next sprints: the conversation with Aditi (10), writing down (11) and the credits (13). So we do not build the layout three times.

**It would help me:** two or three apps, websites or games whose look you like.

### Question 3. What opens when you click on an employee?

**Recommendation: both, as you said.** The small card next to them and the panel on the right. The panel no longer darkens the page, so you can
click from one to the next. If you close the panel, it stays closed until you ask for it. On a phone there is only room for the card, with
a button for the rest.

### Question 4. Do the employees move?

**Recommendation: only when something really happens.** A lamp is on when somebody works. A note goes from desk to desk when work is handed over.
When nobody works, the office is quiet, and each desk says what comes next ("Monday, 8:00: stock report"). Nobody types or walks only to
look busy. Otherwise you could not trust what you see.

### Question 5. How do the employees look?

**Recommendation: simple drawn figures with their name and a small sign "AI".** Real people look different. No photos and no faces made by an
AI, so that nobody believes Rohan is a real person.

### Question 6. Can you write to them in a room?

**Recommendation: no. In the rooms you read, and you write to Aditi** (D43). That comes in sprint 10. If you could give orders to everybody,
nobody would know who decides.

### Question 7. How do we know that it is good?

| Check | Good enough if |
| --- | --- |
| The checkpoint above | You do it alone, without my help |
| Somebody who has never seen the app looks at the office for one minute: "Who works? Who waits for whom? What must the owner do?" | 3 of 3 right |
| You give points for "it feels like a company" | 4 of 5 (it was 2 to 3 in sprint 8) |
| It runs smoothly on your laptop with 12 employees, and with 40 | No visible jerks, measured |

## What to cut first

| Order | Cut | Saves | What remains |
| --- | --- | --- | --- |
| 1 | Control as one page (S9-10) | 2 h | Decisions and Rules as two pages |
| 2 | The third zoom level, one desk (part of S9-06) | 3 h | The room shows the desks, the card shows the details |
| 3 | The panel in two parts (part of S9-09) | 2 h | One long panel, but it no longer darkens the page |

**Never cut:** the drafts before building, the rooms with zoom, the small card, the real conversation, the list for the phone.

## Smaller choices

| Choice | Reason |
| --- | --- |
| **"Company" becomes "Office", "Overview" becomes "Home".** "Employees" moves into the office as a list, with hiring | Two pages showed the same people (point B of the talk). Old links keep working |
| **The chart of today stays** as a second view, with "Show how this goes" | It shows who reports to whom better than rooms do |
| **The draft decides about the tool:** a small part of our own, or the library `@xyflow/vue` | Vue Flow from design-v3 was closed in November. This is its successor |
| **"Linked with" means two things,** and both are visible: who reports to whom, and who worked together in the last 30 days | Both come from the records |
| **Staff see the office without amounts** | As everywhere (D29) |
| **No new table** | Everything is put together from the tasks, so it can never say something else than they do |

## Order of work

1. Decisions (S9-01), then the drafts (S9-02). **Stop until Mohit has chosen.**
2. The frame and Home: S9-03, S9-04.
3. The office: S9-05, S9-06, S9-07, S9-08, S9-09.
4. For everybody, and small things: S9-11, S9-10.
5. Try it, report: S9-12, S9-13.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible; `ruff check`,
`ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board status changes in the same commit.

## Board

Mark Status as To do, In progress, Done or Blocked, in the same commit as the work. Hours are estimates and include tests.

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S9-01 | Plan | Record Mohit's answers in `decisions.md`, from D92 on | Every question above has a decision, or stays open with a reason | 1 | To do |
| S9-02 | Design | **Three drafts to click,** outside the app, with made-up content: A, B and C, each with Home, the menu and the places for sprints 10, 11 and 13 | They open on the laptop and on a phone. How smoothly they move and how much memory they take is measured on this laptop and written here. **Mohit has chosen** | 6 | To do |
| S9-03 | Frontend | **The frame:** five entries (six for a business with goods and clients); on the phone one button; company, e-mail and log out behind one button at the top | Every page of today can still be reached, also with old links; the head takes at most an eighth of a phone screen (tests) | 4 | To do |
| S9-04 | Frontend | **Home:** "Needs you" first and large, empty boxes one line | Right with a request, without one, in a new company, and for staff (tests) | 3 | To do |
| S9-05 | Backend | **What the office needs:** the last finished work, what comes next and when, who worked together, the conversation of a task, and one number for each room that exists already (days of stock left, unpaid bills, open enquiries) | The conversation is put together from saved hand-overs, results and decisions, word for word. It also works for a restock with "Change" and for a refused one. Staff see no amounts; isolation test (tests) | 6 | To do |
| S9-06 | Frontend | **The office:** rooms, desks, zoom and moving with mouse, fingers and keys, three levels | From far: which rooms work, wait or need you. Nearer: who does what. Near: one desk. Lines show who waits for whom, and a hand-over moves once, when it happens (tests) | 13 | To do |
| S9-07 | Frontend | **The small card next to the employee** | Says what happens now, who asked, for whom they wait, the last finished work and what comes next. Stays inside the screen, closes with Esc, and follows live (tests) | 4 | To do |
| S9-08 | Frontend | **The conversation,** from the card and from a room | A restock can be read from start to end, also an old one; an empty one says why it is empty; nothing can be written here (tests) | 4 | To do |
| S9-09 | Frontend | **The panel on the right** does not darken the page any more, and has two parts: Work, and Job with the rules | The next employee can be clicked while it is open; everything of today is still in it (tests) | 3 | To do |
| S9-10 | Frontend | **Control:** Decisions and Rules on one page | Old links lead there (tests) | 2 | To do |
| S9-11 | Frontend | **For everybody:** the list on the phone, keyboard, screen reader, less motion, never only a colour | The checkpoint also works on a phone width, and without a mouse. Smooth with 12 and with 40 employees, measured | 3 | To do |
| S9-12 | Review | Played with the real model; [demo script](../demo-script.md), README and pictures brought up to date | The checkpoint works. Every step of the demo script fits the new pages | 2 | To do |
| S9-13 | Review | `plan/reports/sprint-09-report.md`, backlog, roadmap, preview of sprint 10 | CI green on the last commit | 1 | To do |

## What I need from Mohit

| What | When | How long |
| --- | --- | --- |
| A yes to the plan, or what should change | Now | |
| Two or three apps, websites or games with a look you like | Before the drafts | 5 minutes |
| Choosing a draft | First day | 15 minutes |
| Name, link, rules and exact date of the competition | Soon, for the roadmap | 5 minutes |
| Trying it, and asking one person who has never seen it | Last day | 45 minutes |
| Finding somebody who wants to start a business and has never seen the app, for the demo on 6 to 8 January | During December | |

## Risks watched

- **It looks nice and says little.** So the check is three questions to somebody new, not "do you like it?".
- **The laptop is busy.** It has 7.8 GB of memory, and about 0.6 GB was free while everything ran. The drafts are measured before one is
  chosen.
- **Taste takes time.** At most two rounds of drafts. Colours and small things can change later, the structure should not.
- **The office is empty in a new company.** Then each desk says what comes next, and the office offers the first work.

## Out of scope for this sprint

Writing to Aditi (sprint 10); writing down purchases and sales (11); tasks for people (12); the control room and credits (13); screens in Hindi
(20); moving employees by drag and drop; changing rooms or departments of a company that exists (18).

## Prompt to start this sprint in a new chat

```text
Start sprint 9 of BusinessOS. Work like a scrum master, as you did in the sprints before.
Repo: C:\vscoding\Business_OS\Business_OS. The branch sprint-09 exists already, with the plan in it.
Follow plan/start-a-sprint.md step by step. The board is plan/sprints/sprint-09.md.

My answers to the questions on the board: I agree with your recommendations.
I like the look of these apps or games: ...
The competition is: ... (name or link, rules, exact date)

Begin with the three drafts of the office. Build nothing in the app before I chose one.
```
