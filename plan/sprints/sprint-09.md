# Sprint 9: The office

**Status:** built on 2026-12-15, [report](../reports/sprint-09-report.md); not in `main` yet. Mohit answered on 2026-12-15: **yes to every recommendation** (D97 to D100). Question 1 was answered before (D92).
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
| Every hand-over is saved as a task of its own, with the time and the result in one plain sentence, for example "Yes, there is enough: after this purchase of ₹7,992, ₹2,57,408 is left" | Nobody can read this as a conversation. The pieces lie in several tasks. **The question is not saved as a sentence,** only who was asked for what |
| The panel on the right | It darkens the page, so you cannot click on the next employee while it is open |
| When the next planned work comes, for each employee (`services/profile.py`) | Only visible at the bottom of the profile |
| Seven or eight entries in the menu | On a phone the head fills a quarter of the screen |

**So the conversations can be real.** We only have to put together what is saved. No AI writes anything for it, and it costs nothing.
The answers are word for word. For the questions we use one fixed sentence for each kind of work, and the window says so.

## What you will see at the end

1. **Three drafts to click**, on the first day. You choose one. Only then something is built. They are in [plan/drafts/office](../archive/drafts/office/README.md).
2. **The office:** each department is a room, each employee has a desk, Aditi sits in the middle. From far away you see which rooms work.
   Zoom in, and you see who does what. Zoom in more, and you see one desk.
3. **A click on an employee:** next to them a small card says what happens now, who asked for it, for whom they wait, what they finished
   last and what comes next. On the right the panel opens as today.
4. **Lines between employees** who work together now. When work goes from one to another, you see it move.
5. **"Show the conversation":** "Aditi: Please check if there is enough money for this. Rohan: Yes, after this purchase ₹2,57,408 is left."
6. **A menu with five entries:** Home, Office, Money, Stock or Clients, Control.
7. **Home:** what needs you stands first and large. Empty boxes are one line.

## Questions, with my recommendation

Mohit answered on 2026-12-15: **yes to every recommendation** (D97 to D100).

### Question 1. Do you agree with the new plan?

**Yes, on 2026-12-14** (D92). The [roadmap](../roadmap.md) has 13 sprints until the end of February, in four steps. Three things in it were new:

| New | Why |
| --- | --- |
| **The app goes online in the middle of January** (sprint 15), not in the last sprint | Four weeks of real use by two owners are worth more than anything I can write on a slide. About $5 to $15 a month, a guess. I ask again before anything costs money |
| **The order of sprints 16 to 19 is decided after the next demo** | The owners will tell us what they miss |
| **One sprint for a page of the business** (sprint 16) | You and Owner 1 want an app or website for the business, and Owner 2 a place where clients see their quotes. This is the safe version: our code makes the page, the AI only writes the texts |

### Question 2. How should the office look?

| Draft | How it looks | Good | Bad |
| --- | --- | --- | --- |
| **A. Tilted rooms** | Rooms seen from above at an angle, like a doll's house. It looks 3D, and it is drawn flat | Text stays sharp. Light for this laptop and for phones. Works with the keyboard | You cannot walk around a room |
| **B. Real 3D** | A real space that you can turn | The biggest "wow" | Heavier: more memory, and seconds until it appears on a slow phone. More work for people who do not use a mouse |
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
| It runs smoothly on your laptop with 12 employees, and with 40 | No visible jerks, measured: 95 of 100 pictures come within 33 milliseconds, none takes longer than 100 |

At the end of the sprint the agent plays all of it alone. You do it after sprint 13, and somebody new does it in the demo (D94, D96).

### Question 8. The menu on a phone: one button, or a bar at the bottom?

The plan said "on the phone one button". While planning I saw that a button hides the two pages you need most behind two taps.

**Recommendation: a bar at the bottom, like in most apps on a phone:** Home, Office, Aditi (from sprint 10), Money, Menu. Everything else stands in
Menu. At the top there is only the name of the company. The drafts show it.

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
| **The office is a small part of our own,** without a library, when draft A or C is chosen. With draft B it is `three` (free, MIT), loaded only on this page | Vue Flow from design-v3 was closed in November. Its successor `@xyflow/vue` draws charts, not rooms |
| **"Linked with" means two things,** and both are visible: who reports to whom, and who worked together in the last 30 days | Both come from the records |
| **Staff see the office without amounts** | As everywhere (D29) |
| **No new table, no migration** | Everything is put together from the tasks, so it can never say something else than they do |
| **Control has three parts:** Decisions, Rules, This company | "This company" holds what stood at the bottom of the page Company: the AI and its terms, archiving, made-up records. Sprints 10 to 12 put their settings there |
| **What no AI employee may ever do** stays at the bottom of the office | Staff must be able to read it, and Control is only for the owner |
| **An AI employee without a job description says "No work yet",** not "Free" | The candle sample has one (Kabir). "Free" would promise something |

## What the five sprints share

Decided once, here. Each board says which row it uses.

| What | Made in | Used in | How |
| --- | --- | --- | --- |
| **The right side** | 9 | 10, 12 | One place, one panel at a time: employee, conversation, the talk with Aditi, later a person. `components/SidePanel.vue` |
| **The one box** where you ask or write down | 10 | 11 | `components/talk/TalkInput.vue`, in the window with Aditi and on Home. One address: `POST /companies/<id>/talk` |
| **Kinds of work that do not stand in a job description** | 10 | 11, 12 | `TaskKind.built_in`. Job descriptions of existing companies are never changed (D32, D42) |
| **Kinds of work nobody else may see** | 10 | 11 | `TaskKind.private`. Left out of every list, see [sprint 10](sprint-10.md) |
| **Settings of a company** | 9 (the page) | 10, 11, 12 | Control, "This company". Saved in `Company.settings`, new keys: `usual`, `keep_in_hand_minor` (11), `start`, `business.channels` (12) |
| **A link that works once** | 12 | 13 | Table `invitations`, with a kind: staff, owner, password |
| **Home, from top to bottom** | 9 | 10, 11, 12 | First steps (12), the one box (11), Needs you, Done without asking you, brief and key numbers, How it goes (10), team today |
| **Measuring** | each | 14, 20 | A file in `backend/evals/` and a command `flask --app wsgi check-...`, like `check-builder` |

## How it is built

Facts from the code on 2026-12-14. If something is different when you start, the code wins; write it down here.

### Backend (S9-05)

**`core/task_kinds.py`:** `TaskKind` gets `asks: str | None = None`, the fixed sentence with which a colleague is asked. All six kinds that a playbook hands out need it:

| Kind | `asks` |
| --- | --- |
| `inv.stock_report` | Please look at the stock. What runs low, and what can we still make? |
| `inv.restock_plan` | Please plan what to buy, from whom, and when it arrives. |
| `fin.funds_check` | Please check if there is enough money for this. |
| `cw.read_enquiry` | Please read what this client wants, and find it in our price list. |
| `cw.client_check` | Does this client still owe us anything? |
| `cw.write_quote` | Please work out the quote and write the letter. |

A test goes through `playbooks_data/*.json`: every step has a kind with `asks`.

Built with two small differences, so that the talk reads in the right order: a part that waits for another part has no line until its turn, and then has the time it
became free; and a request that was closed without the owner (nobody answered, records changed, done by a rule) is a note of the kind `closed`, not a sentence of
the owner.

**`core/key_numbers.py`:** `KeyNumber` gets `department: str | None = None`. `stock_days_left` → `inventory`, `open_purchase_orders` → `procurement`,
`open_enquiries` and `orders_this_week` → `sales`, `running_jobs` → `service`, `unpaid_invoices` → `finance`, `open_tasks` → `leadership`.
`services/overview.py` gets `room_numbers(company, *, with_money) -> list[RoomNumber(department_id, key, label, unit, value, note)]`: for each department the first
registered number of an enabled pack that has a value. It does not depend on the list in the template. Without money the note of `unpaid_invoices` is left out, as in
`key_numbers()`. **Measured on four samples: all key numbers of a company take 6 to 8 milliseconds, the first time up to 96,** so they can be part of the live answer.

**`services/live_status.py`:** `MemberNow` gets two fields and a new state, `LiveStatus` three fields.

| Field | What | From |
| --- | --- | --- |
| `MemberNow.state` | one more state `no_job` | `Member.current_spec_id is None` |
| `MemberNow.last` | `LastWork(task_id, title, headline, finished_at)` or None | The newest task with status `done` of this employee. **`Task.updated_at` is not the time of finishing** (the owner's mark changes it). Use the latest `Run.finished_at` of the task, or `Approval.decided_at` if that is later. One helper for all: `task_history.finished_at(company_id, task_ids) -> dict` |
| `MemberNow.next` | `NextWork(label, starts_at)` or None | Triggers: make `profile._works_when` a function for all members at once, `profile.works_when(company_id) -> dict[member_id, list[WorkTime]]`. The first with a time, else the first without one |
| `LiveStatus.rooms` | `list[RoomNumber]` | `overview.room_numbers` |
| `LiveStatus.worked_together` | `list[Pair(a_id, b_id, times)]` | Parts of the last 30 days joined with their parent, counted by the two employees |
| `LiveStatus.recent` | `list[RecentHandover(task_id, from_id, to_id, title, at, what)]`, `what` is `asked` or `answered` | Parts created, and parts finished, in the last 2 minutes. So a quick hand-over is seen even if it began and ended between two looks |

`live_status(company_id, *, with_money)` is called by `GET /companies/<id>/org/live` (staff may read it). In `api/schemas.py` the new models are `LastWorkOut`, `NextWorkOut`,
`RoomNumberOut`, `WorkedTogetherOut`, `RecentHandoverOut`; `headline` is null for staff when the kind is `owner_only` (the helper `_hidden` in `api/tasks.py` moves to
`api/hiding.py`, so that tasks, live and conversations use the same one).

**New `services/conversations.py`** and **`api/conversations.py`** (blueprint `conversations`, add it in `api/__init__.py`), both routes `@company_access(role="staff")`:

| Route | Answer |
| --- | --- |
| `GET /companies/<id>/conversations?member_id=&department_id=&cursor=&limit=20` | Tasks at the top (`parent_id IS NULL`), newest first with `paginate`, in which this employee, or somebody of this room, led or did a part. Each with `task_id, title, status, started_at, member_ids, last_line` |
| `GET /companies/<id>/tasks/<task_id>/conversation` | The same, with all `lines`. For a part it climbs up to the task at the top |

A line is `key, kind, at, from_id, to_id, text, hidden, task_id`; `from_id` or `to_id` is null for the owner and for the clock. The order is the time, then the order below.

| `kind` | Who | Text |
| --- | --- | --- |
| `started` | the owner, or the clock | "You asked for this.", or `input["because"]` ("Every Monday at 8:00") |
| `asked` | leader → colleague | `TaskKind.asks`, else the title of the part |
| `answered` | colleague → leader | `result["headline"]`, word for word |
| `waits` | colleague | For a part that is not done: working, waits for a colleague, tries again later, needs help, with `status_reason` |
| `asked_owner` | leader → the owner | `Approval.summary`, one for each round |
| `owner` | the owner → leader | By `Approval.status`: approved "Yes."; rejected "No." and the reason; changed "Please change it:" and the reason; expired, withdrawn, outdated: the reason; by_rule "Done without asking you. Your rule allows it." |
| `done` | leader | `Approval.outcome["headline"]`, or the headline of the top task if nobody was asked |
| `stopped` | leader | cancelled, failed, needs_help: `status_reason` |

- Parts of parts are followed up to `delegation.MAX_DEPTH`. Names of people who left come from `OrgGraph.former`.
- Everything for one page of the list is read with a fixed number of queries: tasks, parts for each depth, approvals, runs. A test counts them.
- **Staff:** for `owner_only` kinds, and for every line from an `Approval`, `text` is null and `hidden` is true. The page then says "Only the owner sees this."
- Nothing is written by this service. Nobody can add a line.

**Tests** (`tests/test_conversations.py`, `tests/test_live_status.py`, `tests/test_isolation.py`): a whole restock; one with "Change" and two rounds; a refused one; an
expired one; one done by a rule; a quote; a single report started by the clock; a part that needs help; an employee who left; staff; another company gets 404.

### The frame (S9-03)

| File | What |
| --- | --- |
| `src/router.js` | Names and paths: `home` `/`, `office` `/office`, `control` `/control` with the children `decisions`, `rules`, `this-company`. The old paths `/company`, `/employees`, `/decisions`, `/rules` become redirects that keep the query: `redirect: (to) => ({ name: 'office', query: to.query })`, `/employees` with `view: 'list'`. The guard sends to `home`. Control needs the owner |
| `src/lib/menu.js` | `menuOf(session)` gives the entries with name, label and sign. Both bars read it, so no page can be missing in one of them. Order: Home, Office, Money, Stock, Clients, Control |
| `src/layouts/AppLayout.vue` | Becomes small: `components/frame/TopBar.vue`, `BottomBar.vue` (below 48rem), `AccountMenu.vue` (companies, add a company, e-mail, log out, and on the phone the entries that do not fit into the bar) |
| `src/components/AppIcon.vue` | Our own small drawings for the menu. No icon library is installed |
| Texts that name a page | Found with `grep -rn "Overview\|Company\|Employees\|Decisions\|Rules"`: `EnquiryCard.vue:96`, `EmployeeProfileDrawer.vue:210`, `TrustLevels.vue:42` and `:143`, `DecisionsView.vue:45`; backend `services/trust.py:175`, `workforce/hiring.py:138`; `.env.example`, root `README.md`, `.github/workflows/ci.yml` (it asks for `/company`) |

On a phone the head is the name of the company (48 pixels) and the line "Sample company" (28): together less than an eighth of 844 pixels.

### Home (S9-04)

`git mv src/views/OverviewView.vue src/views/HomeView.vue`. Order from top to bottom: **Needs you** over the whole width; **Done without asking you**; brief and key numbers side by
side; **Team today**, at most four lines and "See everybody in the office". `TaskPanel.vue` gets `short`: empty means one line without a box. Staff see key numbers and Team today. One slot
stays free above "Needs you" for sprints 11 and 12.

### The office (S9-06 to S9-09, S9-11)

`views/OfficeView.vue` replaces `CompanyView.vue` and `EmployeesView.vue`. The view stands in the address: `?view=rooms|chart|list`; without it a screen below 48rem starts with
the list. All three get the same data: `useOrgStore` (who is there) and `useLiveStatusStore` (what they do), which follow the stream through `useFollowing` as today.

| File | What |
| --- | --- |
| `src/lib/office.js` | Pure functions, taken from the draft: `layoutRooms(departments, members)` (rooms and desks on a plan: leadership in the middle, the others around it in the order of the departments, the same input always gives the same plan), `project(x, y, z)`, `boundsOf(plan)`, `roomState(members)` (the most urgent wins: needs help, waits for you, works, waits for a colleague, free), `cardPlace(desk, card, frame)` (stays inside), `newNotes(recent, seen)` |
| `src/composables/useZoom.js` | Place and size of the picture. Mouse: drag and wheel. Fingers: drag and pinch. Keys: arrows, `+`, `-`, `0` for everything. `level` is `far`, `near` or `desk`. While it moves, the picture is only shifted and scaled (`transform`); when it stands still it is drawn sharply again. Text does not grow with the zoom |
| `src/components/office/OfficeScene.vue` | Floor, rooms, lines and notes as one SVG (hidden from screen readers), the desks above it as buttons |
| `OfficeDesk.vue` | One `<button>`: figure, name, sign "AI", state as a sign and a word, never only as a colour. The name for screen readers is the whole sentence, from `nowSentence` in `lib/live.js` |
| `OfficeLines.vue` | `pairsOf(live.handovers)` as lines; a note moves once for each new entry of `live.recent`. At the first look everything counts as seen. With "less motion" the line only lights up |
| `DeskCard.vue` | What happens now, who asked, for whom they wait, last finished, what comes next; buttons "Show the conversation" and "More". Esc closes it and gives the focus back to the desk |
| `OfficeList.vue` | The same people by room, for the phone and for everybody who prefers a list; with `HireBox` for the owner |
| `components/SidePanel.vue` | An `<aside>` at the right, 26rem wide, whole screen below 48rem. **Not the Drawer of PrimeVue:** without darkening it still keeps the Tab key inside. Esc closes it. If it was closed, it stays closed (`useRemembered('office.panel')`) |
| `components/EmployeePanel.vue` | From `EmployeeProfileDrawer.vue`, in two parts: **Work** (now, buttons to ask for work, recent work, when I work) and **Job** (what I do, what I may do, rules and trust, performance) |
| `components/conversation/ConversationView.vue`, `ConversationList.vue` | Like a chat, the owner's side at the right. At the top: "The answers are word for word. The questions are fixed sentences of the app." There is no field to write |

Selected in the address: `?member=` (card and panel), `?conversation=<task id>`, `?task=` as today. An office without work says what comes next and offers the first work from `requests_to`.

**Tests:** `lib/office.js` with 1, 5, 12 rooms and 1 to 60 people (no desk on another one, everything inside, the same every time); the components for what they say, not for
pixels; old links; the checkpoint by hand with the keyboard only.

**How smoothness is measured:** Edge through playwright, 5 seconds of zooming and moving, the times between two pictures, with 12 and with 40 employees. The script is the one of the
drafts, `plan/archive/drafts/office/measure.mjs`.

## The drafts, measured

On this laptop on 2026-12-14, with [measure.mjs](../archive/drafts/office/measure.mjs). All numbers are in the [README of the drafts](../archive/drafts/office/README.md).

| | A, tilted | B, real 3D | C, flat |
| --- | --- | --- | --- |
| Laptop: 95 of 100 pictures within, with 6, 12 and 40 employees | 17 ms | 17 ms | 17 ms |
| Laptop: memory of the whole browser | 640 to 713 MB | 783 to 932 MB | 625 to 675 MB |
| Imitated cheap phone (processor four times slower), 12 employees | 33 to 50 ms | 50 to 67 ms | 33 to 50 ms |
| Imitated cheap phone: until the office is there | 0.4 s | 3 to 6 s | 0.3 s |
| Loaded on top of the page, packed | nothing | 141 KB | nothing |

The recommendation stays **A**. One thing for the build (S9-11): on the imitated phone, A with 12 employees is sometimes above 33 ms.
The line of question 7 is about the laptop, where it is far inside.

## Order of work

1. The drafts (S9-02), made while sprints 9 to 13 are planned. **Stop until Mohit has chosen** and has answered the questions of all five (S9-01).
2. S9-05, because the pages need it.
3. The frame and Home: S9-03, S9-04. From here on the app has its new names.
4. The office: S9-06, S9-07, S9-08, S9-09.
5. For everybody, and small things: S9-11, S9-10.
6. Try it, report: S9-12, S9-13.

**Definition of done for a task:** its acceptance check passes and is covered by a test where possible; `ruff check`,
`ruff format --check`, `pytest`, `npm run lint`, `npm test` and `npm run build` are green; its board status changes in the same commit.

## Board

Mark Status as To do, In progress, Done or Blocked, in the same commit as the work. Hours are estimates and include tests.

| ID | Area | Task | Acceptance check | Hours | Status |
| --- | --- | --- | --- | --- | --- |
| S9-01 | Plan | Record Mohit's answers in `decisions.md`, from D97 on | Every question above has a decision, or stays open with a reason | 1 | Done |
| S9-02 | Design | **Three drafts to click,** outside the app, with made-up content: A, B and C, each with Home, the menu and the places for sprints 10, 11 and 13 | They open on the laptop and on a phone. How smoothly they move and how much memory they take is measured on this laptop and written here. **Mohit has chosen** | 6 | Done |
| S9-03 | Frontend | **The frame:** five entries (six for a business with goods and clients); on the phone a bar at the bottom (question 8); company, e-mail and log out behind one button at the top | Every page of today can still be reached, also with old links; the head takes at most an eighth of a phone screen (tests) | 4 | Done |
| S9-04 | Frontend | **Home:** "Needs you" first and large, empty boxes one line | Right with a request, without one, in a new company, and for staff (tests) | 3 | Done |
| S9-05 | Backend | **What the office needs:** the last finished work, what comes next and when, who worked together, the conversation of a task, and one number for each room that exists already (days of stock left, unpaid bills, open enquiries) | The conversation is put together from saved hand-overs, results and decisions, word for word. It also works for a restock with "Change" and for a refused one. Staff see no amounts; isolation test (tests) | 6 | Done |
| S9-06 | Frontend | **The office:** rooms, desks, zoom and moving with mouse, fingers and keys, three levels | From far: which rooms work, wait or need you. Nearer: who does what. Near: one desk. Lines show who waits for whom, and a hand-over moves once, when it happens (tests) | 13 | Done |
| S9-07 | Frontend | **The small card next to the employee** | Says what happens now, who asked, for whom they wait, the last finished work and what comes next. Stays inside the screen, closes with Esc, and follows live (tests) | 4 | Done |
| S9-08 | Frontend | **The conversation,** from the card and from a room | A restock can be read from start to end, also an old one; an empty one says why it is empty; nothing can be written here (tests) | 4 | Done |
| S9-09 | Frontend | **The panel on the right** does not darken the page any more, and has two parts: Work, and Job with the rules | The next employee can be clicked while it is open; everything of today is still in it (tests) | 3 | Done |
| S9-10 | Frontend | **Control:** Decisions, Rules and This company on one page | Old links lead there (tests) | 2 | Done |
| S9-11 | Frontend | **For everybody:** the list on the phone, keyboard, screen reader, less motion, never only a colour | The checkpoint also works on a phone width, and without a mouse. Smooth with 12 and with 40 employees, measured | 3 | Done |
| S9-12 | Review | Played with the real model; [demo script](../demo-script.md), README and pictures brought up to date | The checkpoint works. Every step of the demo script fits the new pages | 2 | Done |
| S9-13 | Review | `plan/reports/sprint-09-report.md`, backlog, roadmap, preview of sprint 10 | CI green on the last commit | 1 | Done |

## What I need from Mohit

| What | When | How long |
| --- | --- | --- |
| Two or three apps, websites or games with a look you like | With the answers | 5 minutes |
| Choosing a draft, and answering the questions of sprints 9 to 13 | When the five are planned | 30 minutes |
| Name, link, rules and exact date of the competition | Soon, for the roadmap | 5 minutes |
| Trying it, together with sprints 10 to 13 | After sprint 13 | 60 minutes |
| Finding somebody who wants to start a business and has never seen the app, for the demo on 6 to 8 January | During December | |

## Risks watched

- **It looks nice and says little.** So the check is three questions to somebody new, not "do you like it?".
- **The laptop is busy.** It has 7.8 GB of memory, and about 0.6 GB was free while everything ran. The drafts are measured before one is
  chosen.
- **Taste takes time.** At most two rounds of drafts. Colours and small things can change later, the structure should not.
- **The office is empty in a new company.** Then each desk says what comes next, and the office offers the first work.
- **The fixed questions could look like invented talk.** So the window says it in one line, and a test compares each answer with the saved result.

## Out of scope for this sprint

Writing to Aditi (sprint 10); writing down purchases and sales (11); tasks for people (12); the control room and credits (13); screens in Hindi
(20); moving employees by drag and drop; changing rooms or departments of a company that exists (18).

## The prompt for a new chat

It stands in [start-a-sprint.md](../start-a-sprint.md) and runs sprints 9 to 13, not this one alone.
