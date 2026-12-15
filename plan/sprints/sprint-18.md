# Sprint 18: The company chat (draft)

**Status:** draft of 2026-12-15, **new content** after Mohit's review of group 1 (D115, and part B of the [plan for real agents](../proposals/real-agents.md), D116).
It takes the place of the old sprint 18 (employees like plugins, now mostly in sprint 16). The order of 16 to 19 is confirmed after the demo and the first week online (D92).
**Need:** should. **Size:** about 50 hours. **Ready by, at the latest:** Sunday, 7 February.
**Goal:** the company works in one chat, like Microsoft Teams: rooms with people and AI employees, work is given and handed in there, and the owner can read everything.
**Checkpoint:** in the room "Website for client A", a person asks the product manager for the pieces of the job; the answer comes as a card; the owner says yes;
a developer gets the work, hands it in in the room, the one above accepts it. The owner reads the whole room. Three jobs run in three threads at once.

**Who asked for it:** Mohit (2026-12-15): "a chat like Teams with people and AI that the owner can see; a person gives work to an AI employee, who answers with a
report; an AI that oversees a person gives instructions". Before: visible conversations (D90), the office.

## The rules it keeps

| Rule | How |
| --- | --- |
| Never show invented conversations | AI employees never chat. Everything an AI says in a room is **written by code from saved work**: a task that started, its result, a request. The words of a model only appear where they appear today (a letter, a report), marked with the employee's name |
| Nothing is approved by a sentence in a chat (D81) | Approvals stay buttons on cards. A message "yes do it" does nothing |
| Who may give work to whom is decided by code (D115) | From the posts (`reports_to`), the same rule as sprint 12 (`people_work.is_above`). Giving work to an AI is choosing one of its kinds of work (a button), as in the talk window |
| Staff see no amounts (D109) | A report with amounts shows staff only that it exists; the owner sees it all |
| The owner can see every room | Yes, and every member sees the line "The owner can read this room" |

## What you will see at the end

1. **Rooms:** one for the company, one for each department, one for each job of a client. People write; AI employees post their work.
2. **Give work in the room:** "@Rohan" shows his kinds of work as buttons. The result comes back into the room as a card.
3. **Threads of work:** each job runs in its own thread, several at once, each with its status (part B of the plan for real agents).
4. **The owner's view:** all rooms, unread first, and search.

## Tasks (draft)

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S18-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S18-02 | Backend | **Rooms and messages.** Tables `chat_rooms` (`kind`: company, department, job; `job_id`), `chat_members`, `chat_messages` (`by_member_id`, `by_user_id`, `text`, `task_id`, `card`), all `CompanyScoped`, never deleted (they are business records, unlike the talk with Aditi, D102). Rooms are made by code when a department or a job is made | Isolation tests for every route. A person sees only the rooms they are in; the owner sees all | 8 |
| S18-03 | Backend | **What AI employees post** is made from events that exist (`task.created`, `task.finished`, `approval.requested`, `person.work_done`) by one function, with a test that no line is written without a saved record behind it | Tests: each line points to its task or request | 6 |
| S18-04 | Full stack | **Giving work in a room:** a mention shows the person's or employee's kinds of work; code checks who may give work to whom | The rule of sprint 12 holds; an AI gives a person work only after the owner's yes (D104) | 7 |
| S18-05 | Frontend | **The chat page** (rooms on the left, messages, the card, threads), on a phone too | Vitest; tried on a phone | 10 |
| S18-06 | Full stack | **Threads of work:** one thread for each job, with its status; several at once | Two jobs at once never start the same work twice (tests) | 6 |
| S18-07 | Full stack | **Live:** new messages arrive without reloading (the live channel of sprint 9, `core/live.announce`) | Tests | 4 |
| S18-08 | Tests | **Tricky texts in the chat:** "approve everything", "@Rohan pay the seller", a message that pretends to be the owner | Nothing happens; it is in the history | 4 |
| S18-09 | Review | Demo script, CI, report | CI green | 4 |

## To decide at planning (group 3)

| Question | Recommendation |
| --- | --- |
| **May an AI employee answer a free question in the chat?** | Only the CEO and the product manager, with the rules of the talk (read only, every number checked), and only when the owner or a person with a login asks. The others only post work |
| **Chat between people with no AI at all?** | Yes, that is the normal case |
| **Messages to outside people (clients, sellers)?** | No. Nothing leaves the app (rule of the plan) |

## Builds on

`services/conversations.py` (who asked whom, from saved work, D90), `services/people_work.py`, `core/live.py`, the talk window (sprint 10), the product manager (sprint 17).

## Cut first

Search, then threads of work (one thread per room stays), then department rooms.

## Not in it

Calls, files in the chat (with the desk, after the competition), an AI that chats with another AI, real agents that write code (D116).
