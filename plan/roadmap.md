# Roadmap: from sprint 9 to the competition

**State of 2026-12-14: agreed by Mohit** (D92): the order, going online in the middle of January, and ready on 25 February for the competition at the end
of that month (D89, D93). Open until the next demo: the order of sprints 16 to 19. What each sprint contains is asked when its group is planned.

## Where we are

Sprints 1 to 8 are done and in `main`. An owner describes a business and gets a company with AI employees who prepare restocks, quotes,
bills, reminders and reports, and who ask before anything important. Two owners gave it 3 and 4 of 5; the bar was 4 on average.
Sprint 9, the office, and sprint 10, talk to Aditi, were built on 2026-12-15 ([report 9](reports/sprint-09-report.md), [report 10](reports/sprint-10-report.md)); they go into `main` with the rest of their group.

| Sprint | What it brought | Board | Report |
| --- | --- | --- | --- |
| 1 | Login, companies, the first pages | [Board](sprints/sprint-01.md) | [Report](reports/sprint-01-report.md) |
| 2 | Contacts, money, stock, sample companies | [Board](sprints/sprint-02.md) | [Report](reports/sprint-02-report.md) |
| 3 | The engine that gives out work, and the first AI employee | [Board](sprints/sprint-03.md) | [Report](reports/sprint-03-report.md) |
| 4 | Employees who work together, requests to the owner, the restock | [Board](sprints/sprint-04.md) | [Report](reports/sprint-04-report.md) |
| 5 | Hiring with a sentence, practice run, rules, morning brief | [Board](sprints/sprint-05.md) | [Report](reports/sprint-05-report.md) |
| 6 | From a description to a company, live chart | [Board](sprints/sprint-06.md) | [Report](reports/sprint-06-report.md) |
| 7 | A service business from the enquiry to the payment | [Board](sprints/sprint-07.md) | [Report](reports/sprint-07-report.md) |
| 8 | Speaking, listening, trust, the owner tests | [Board](sprints/sprint-08.md) | [Report](reports/sprint-08-report.md) |

## The plan: four steps, 13 sprints

Each step is one group of sprints: planned together, built one after the other, and **Mohit looks once, at the end of it** (D94).

| Step | Sprints | Result | Mohit looks |
| --- | --- | --- | --- |
| **1. It feels like a company** | 9 to 13 | The next demo: office, talking to Aditi, writing things down, real people, control room and credits | **After 13,** then the demo |
| **2. Ready for strangers** | 14 and 15 | Measured, safe, on the internet, with two real owners | **After 15** |
| **3. It grows with the business** | 16 to 19 | Built while the owners really use it. **Their order is decided after the next demo** | **After 19** |
| **4. The competition** | 20 and 21 | Repaired after real use, rehearsed, ready | **After 21** |

| Sprint | Ready by, at the latest | Name | Checkpoint | Need |
| --- | --- | --- | --- | --- |
| [9](sprints/sprint-09.md) | Fri 18 Dec | **The office** | Mohit follows a restock in the office from start to end, without opening another page | Must |
| [10](sprints/sprint-10.md) | Tue 22 Dec | **Talk to Aditi** | Ten questions of Mohit: every number right, nothing invented, two answers lead to work with one click | Must |
| [11](sprints/sprint-11.md) | Sun 27 Dec | **Write it down** | Ten sentences of a normal day are written down in under five minutes, nine of them right at once | Must |
| [12](sprints/sprint-12.md) | Thu 31 Dec | **A better start, and real people** | Seven friends stand in the company with the right jobs, and two of them get work on the phone and hand it in | Must |
| [13](sprints/sprint-13.md) | Tue 5 Jan | **Control room and credits** | The credits run out, work stops, Mohit adds credits, work goes on by itself | Must |
| | 6 to 8 Jan | **Next demo** with Owner 1, Owner 2 and somebody who has not started yet | At least 4 of 5 on average | Must |
| [14](sprints/sprint-14.md) | Thu 14 Jan | **Right every time** | 98 of 100 pieces of work are right, nothing forbidden is done, the demo works five times in a row | Must |
| [15](sprints/sprint-15.md) | Wed 20 Jan | **Online, with real owners** | Owner 1 writes down a real day and Owner 2 makes a real quote, on their own devices, without us | Must |
| [16](sprints/sprint-16.md) | Tue 26 Jan | **A page for the business** | A stranger asks for something on the page of a business, and minutes later the quote waits for the owner | Should |
| [17](sprints/sprint-17.md) | Mon 1 Feb | **Clients and payments** | A client pays in parts, another one every month, and nothing is forgotten | Should |
| [18](sprints/sprint-18.md) | Sun 7 Feb | **Employees like plugins** | One employee is taken out, another put in, and the open work goes on | Should |
| [19](sprints/sprint-19.md) | Sat 13 Feb | **Projects, HR and the desk** | A job is split for four people, and the app says what is late and why | Could |
| [20](sprints/sprint-20.md) | Fri 19 Feb | **What real use showed** | Both owners give 4 of 5 or more. After this nothing new is built | Must |
| [21](sprints/sprint-21.md) | Thu 25 Feb | **The competition** | Five rehearsals without a mistake, the video is ready | Must |
| | until Sun 28 Feb | Free days | | |

Sprints 9 to 13 are **planned in detail**, checked against the code on 2026-12-14. Sprints 14 to 21 are **drafts**: good enough to start
from, and to be changed by what we learn.

**How real are the dates?** Sprints 3 to 8 were planned at 270 hours and took 28 real hours, nights included. So building is fast. What
needs time is something else: the weekly limit of Claude Code (D95), the reviews, and the owners, who need days to really use it. The dates leave
room for that. If we are faster, the owners get more days. That is worth more than one more feature.

## Why in this order

1. **The office first,** because Mohit and both owners could not see what the employees do, and because every later part needs a place in
   it. The drafts already show where the conversation, the writing box and the credits will stand.
2. **Talking, then writing down.** All three want to talk to Aditi. Owner 1 named writing things down as the basic need, and it works
   best as one sentence in that talk. Without real records every number in the app is empty.
3. **Real people** were the main point of Owner 2.
4. **Control room and credits before the next demo,** as Mohit wished (D91). Then the owners can also be asked what they would pay.
5. **Measure before going online,** then go online **in the middle of January and not at the end.** D77 put the deploy on the first day of
   the last sprint, because no public address was needed. Now there is time, and four weeks of real use are the strongest thing we can
   show to judges. It costs about $5 to $15 a month (a guess), so Mohit is asked first.
6. **Then what makes a business bigger.** The order of 16 to 19 is open, because the demo and the first real days will tell us more than a
   plan can.

## Where we stop and look

| When | Who | Question | If not |
| --- | --- | --- | --- |
| After the drafts, before sprint 9 is built | Mohit | Does one of them feel right? | New drafts. Nothing is built before |
| After sprint 13 and the next demo | Mohit and three people | At least 4 of 5, and would they use it tomorrow? | A repair sprint before anything new |
| End of sprint 14 | The agent measures | 95 of 100 right, or better? | It does not go online |
| One week after going online | The agent and Mohit | Did each owner write something down on four days? | No new features. Find out why first |
| End of sprint 18 | The agent, by the calendar | Is there still a week for repairs? | Sprint 19 is left out |
| After sprint 19, and after 21 | Mohit | Can I show this without fear? | Repairs come first |

**Somebody who wants to start a business and has never seen the app** comes after sprint 13 and not before (D96): a person can see it for the first time
only once, and the start for somebody without a business is built in sprint 12.

## If time gets short

- **Never cut:** 9 to 15, the repairs in 20, and 21. Also never: asking before important things, the history of everything, and the
  tests before each commit.
- **Cut first, in this order:** 19, then 18, then 17, then 16. Inside each sprint "Cut first" says what goes.

## If we are faster than planned

More sprints are possible before 19 February. My order, and Mohit chooses: all own companies side by side on one page (then
sub-companies); employees who ask each other for help, through Aditi; appointments for salons, clinics and classes.

## Later, after the competition

| Idea | Why not now |
| --- | --- |
| AI employees who write and run software | Doing this safely is a product of its own. The safe small version is sprint 16: a page made by our code, with texts by an AI |
| Sub-companies under one main company (D62) | About a sprint. Companies are closed to each other today, and that protection must be opened carefully |
| Employees who team up by themselves | Costs without an end, and hard to check. First through Aditi, see above |
| Two versions of an employee against each other | Needs much more finished work before a comparison says anything |
| Real payments inside the app, a tax invoice | Needs a checked account and a chartered accountant. Sprint 17 shows the way in test mode |
| A room for clients with a chat; booking of appointments; higher prices for urgent work | Wait for owners who ask for it |
| The owner chooses the AI (D57) | With credits an owner pays for work, not for an AI. Mohit chooses it in the control room (sprint 13) |

**No, for good reasons:** an AI employee that pays with real money; free chats between AI employees only to look busy; a clock that
jumps to tomorrow, because buttons already start every work at once.

Every single wish, and where it went: [backlog.md](backlog.md).

## The old numbers

Older documents were written before this plan. They mean:

| They say | Now |
| --- | --- |
| Sprint 9, hardening | [Sprint 14](sprints/sprint-14.md), with the [brief](research/sprint-briefs/sprint-09.md) of sprint 9 |
| Sprint 10, deploy on the first day | [Sprint 15](sprints/sprint-15.md) |
| Sprint 10, competition | [Sprint 21](sprints/sprint-21.md), with the [brief](research/sprint-briefs/sprint-10.md) of sprint 10 |
| Sprint 11, later ideas | Spread over 12, 17 and 19, and "Later" above |

## How each sprint runs

The steps, the rules and the prompt for a new chat stand in [start-a-sprint.md](start-a-sprint.md). In short:

1. **Plan the whole group:** check its boards against what was learned, ask Mohit everything at once, write down the answers.
2. **Build one sprint after the other,** in parts, each with tests and green before the next one. Each sprint has its own branch, commits and report.
3. **Look:** at the end of the group Mohit gets a short list of what to try, at most 60 minutes.
4. **Merge** after Mohit's yes, and the prompt for the next group.
