# The talk before sprint 9

**Held in the chat on 2026-12-14.** This page shows what we knew before. What came out of it:

| Point | Answer | Where it stands |
| --- | --- | --- |
| Layout (part 1) | The panel on the right stays. A click also opens a small section next to the employee. A space that looks three-dimensional, with zoom, rooms, chats and links between employees (D90) | [Sprint 9](../sprints/sprint-09.md), with three drafts first. Points A to E are in it, G is in sprint 20 |
| The conversation with Aditi, the rooms (part 5) | Yes | Rooms in sprint 9, conversation in [sprint 10](../sprints/sprint-10.md) |
| Date of the competition | In about three months. Ready by the end of February 2027, and as many sprints as needed (D89) | [Roadmap](../roadmap.md) |
| The order of the sprints (parts 6 and 7) | **Replaced** | [Roadmap](../roadmap.md), agreed on 2026-12-14 (D92) |
| The questions of the set-up | Look at other apps first. Done: [other apps](../research/other-apps.md) | [Sprint 12](../sprints/sprint-12.md) |
| New: an area for Mohit as admin, and credits (D91) | Part of the next demo | [Sprint 13](../sprints/sprint-13.md) |
| Choosing the AI (part 2), sub-companies (3), HR (4), an app made by the employees | Not talked about again. My proposal stands in the [backlog](../backlog.md) | Sprints 13, later, 19, and 16 |

Everything below is the preparation, as it was.

**For:** Mohit and Claude. **Time:** about 60 minutes. **Comes from:** D44 (layout), D57 (choosing the AI), D62 (sub-companies).
The pictures show sample companies, taken on 2026-12-14. Recommendations are proposals; you decide (D16). What the three
owners said belongs into this talk too, so it comes after their tests.

**Update of 2026-12-14 (D86):** Mohit wants to plan sprint 9 only after this talk, with more time for the layout, because he has not
said yet what he wants. What the competition does not need now stands under "Sprint 11" in the [roadmap](../roadmap.md): the
software company, teams, sub-companies, HR and choosing the AI. Parts 2 to 4 are only needed if he wants one of them earlier.

## 1. The layout (25 minutes or more)

**Mohit speaks first:** how should it look and feel? Which apps or websites do you like? What should an owner see first? Then we
look at two or three simple drafts. My table below is only a start.

Look at each picture and say: **keep, change, or remove?**

| Screen | Picture |
| --- | --- |
| Overview | [empty](before-sprint-9/01-overview.png), [with a request](before-sprint-9/10-request.png), [on a phone](before-sprint-9/12-phone.png) |
| Company, and a profile | [chart](before-sprint-9/02-company.png), [profile](before-sprint-9/03-profile.png) |
| Employees | [list and hiring](before-sprint-9/04-employees.png) |
| Money, Stock, Clients | [money](before-sprint-9/05-money.png), [stock](before-sprint-9/06-stock.png), [clients](before-sprint-9/07-clients.png) |
| Decisions, Rules | [decisions](before-sprint-9/08-decisions.png), [rules](before-sprint-9/09-rules.png) |
| Add a company | [first page](before-sprint-9/11-new-company.png) |

What I see, and what I would do:

| Question | What is there now | Choices | My recommendation |
| --- | --- | --- | --- |
| **A. The menu** | Seven or eight entries. On a phone it needs two rows, and the head fills a quarter of the screen | Leave it; one menu button on the phone; fewer entries | **One button on the phone, and fewer entries** (B, C) |
| **B. Company and Employees** | Two pages show the same people | Leave both; one page with the chart, the list and hiring | **One page.** The list is good on a phone, the chart on a laptop |
| **C. Decisions and Rules** | Two pages, and since sprint 8 also "What ... may do alone" in the profile | Leave; one page "Control" | **One page "Control"**, with a link to the profile |
| **D. The home screen** | Up to five boxes. Empty boxes are as large as full ones | Leave; hide what is empty | **"Needs you" large at the top.** Empty boxes become one line |
| **E. The profile** | Long: work, results, trust, job, limits | Leave; two parts, "Work" and "Job" | **Two parts** |
| **F. Talking to the CEO** | The owner opens the profile of Aditi and presses buttons (D43) | Leave; a place on the home screen with the same buttons | **A real conversation with Aditi**, see part 5. This row was written before your review |
| **G. Hindi screens** | The app is in English, only "Listen" speaks Hindi | Leave; translate everything; translate the request card only | **Decide after the tests.** If two of three owners were stuck because of English, the request card first |

**If you agree with A to E:** about 14 hours, so a third of sprint 9. Nothing in the backend changes.

## 2. The owner chooses the AI (10 minutes)

**What we know:** the server has one setting for all companies (`MODEL_ROUTES_FILE`). Samples may use Gemini or Claude, a real
company only Claude, and only after its owner agreed (D68). Keys never appear on a screen.

| Question | Choices | My recommendation |
| --- | --- | --- |
| One choice for everything, or for each company? | All; each company | **Each company.** A sample may use the free AI, a real one may not |
| What can be chosen? | Names of models; plain words | **Plain words:** "Claude", "Gemini (free, samples only)", "No AI". One line each: where the text goes, and what it costs |
| A stronger, more expensive model? | Yes; no | **No**, until one task is measured where the cheap one is not good enough |
| When? | Sprint 9; later | **Sprint 9, only if the layout leaves room** (about 6 hours). Judges do not need it |

## 3. Sub-companies (5 minutes)

**What we know:** one company can have five lines of business, with one team and one cash box (D62). Your idea: about five
sub-companies under one main company, and one CEO above them all.

| Choice | Good | Bad |
| --- | --- | --- |
| A. As today: lines in one company | Works now. Enough for Owner O3 | One cash box for everything |
| B. A page that shows several companies side by side | About 8 hours. No CEO above, only numbers | Not your whole idea |
| C. A main company with its own CEO | Your idea | A whole sprint. Companies are closed to each other today, and that protection has to be opened carefully |

**My recommendation: A until the competition, then C.** Ask the owners: "Would you want two companies, or one with two parts?"

## 4. HR (2 minutes)

An AI employee for HR needs attendance and leave records (D59). There are none. **Recommendation: after the competition.**

## 5. What you missed when you tried the app (15 minutes)

You gave the sample software company **2 to 3 of 5** on 2026-12-14. These are your points, and my proposals. The hours are
guesses.

| What you said | What is there now | My proposal | Hours |
| --- | --- | --- | --- |
| **I cannot talk to the CEO like a person, and she does not help me decide** | Buttons and fixed forms only. A chat was in the approved design (design-v3 §8) and was never built | **Build it first.** You ask "What should I do next?" in English, Hindi or Hinglish. Aditi answers from the records of the company and says which records. If work comes out of it, she shows a button or a card; you press it. Code still calculates, and nothing is approved by chat (D31, D81) | 15 |
| **I cannot see where the employees work** | The steps of each task are saved, but hidden in the task and the profile | **A room for each employee:** what they do now, what waits, what they finished | 8 |
| **I cannot see what they say to each other** | Handovers between employees are saved: who gave what to whom, and what came back | **Show them as a conversation in the room.** Only what really happened; nothing invented to look busy. You read along, and talk to the CEO (D43) | 5 |
| **Two employees should be able to team up by themselves** | Fixed teams for fixed work: a restock, a quote | **Later, and through the CEO:** an employee asks for help, the CEO allows it within limits. Free chats between AIs cost money without an end and are hard to check | open |
| **A software company needs several developers (front end, back end), a scrum master, HR or a manager, and skills** | Sales, delivery and support. An AI employee exists only if it can really work (D59) | **People first:** several developers as people, with their skills in the chart, so that work goes to the right one. **Then one AI project manager** who splits a job into tasks and says what is late. AI programmers who write software are another product | 10 for people with skills and the project manager |

**My order:** the conversation with the CEO, then the rooms with the conversations, then the software company.

**To decide here:** may the owner also write to a post below the CEO? D43 says no. I would keep it: the room is for reading.

**Update after Owner 1:** the conversation and the rooms were missed again. The biggest gap is another one: **an owner cannot write
down what was bought, made, used or sold.** See [what the owners found](../research/owner-tests/findings.md). My order is now: writing
it down, the conversation, the rooms. That is about 42 hours, so a sprint without the layout.

## 6. What sprint 9 becomes (3 minutes)

The roadmap says: repair what the owners found, 30 or more test stories, tests against tricky texts, and the demo five times in
a row. Login, limits and backups for an open address come too (D77). With the layout (14 hours) it is full, and part 5 adds about 28 hours
for the conversation and the rooms.

**My recommendation: one more sprint.** Sprint 9 becomes the conversation with the CEO, the rooms, the layout A to E and what
the owners found. The hardening gets its own sprint after it, then deploy and competition. You said earlier that sprints may be
added (D44). If the date of the competition does not allow it, the rooms and the layout shrink first, not the hardening.

## 7. The order after all three owners

What [the owners found](../research/owner-tests/findings.md) is more than one sprint (about 42 hours). My proposal, and the hours are guesses:

| Sprint | What | Hours |
| --- | --- | --- |
| **9: talk and write down** | The conversation with Aditi (15). Write down what was bought, made, used or sold with one sentence in that conversation, then one tap (14). Numbers on the home screen that fit the business (8). The home screen itself (5) | 42 |
| **10: see and share the work** | The rooms with the conversations between employees (13). Real people: roles in the set-up, reporting lines, logins, tasks (27) | 40 |
| **11: right every time** | Hardening as planned, and the measurement with about 100 pieces of work | a sprint |
| **12: deploy and competition** | As planned for sprint 10 | a sprint |
| **Later** | The rest of the layout, cash reserve, report for a quarter, one week for quotes, "the client wants a change", Analyst, plugins, files, a door for other apps. Small ones fill gaps in 9 and 10 | |

**Why the conversation first:** all three want it, and it also solves the biggest gap of Owner 1. Writing things down becomes one sentence to
Aditi instead of a form. This replaces the order in part 5 and the proposal in part 6.

**It depends on the date of the competition.** If there is only time for three sprints, 10 moves behind the competition.

## Please decide

1. Layout A to E and G: yes or no for each.
2. Which of the drafts for the layout?
3. Is anything under "Sprint 11" needed earlier?
4. The conversation with the CEO and the rooms: in sprint 9?
5. When is the competition?
6. The order in part 7: yes, or what comes first instead?
7. An app made by the employees: only a door for other apps first, after the competition?
8. Which questions of the set-up should be better?
