# Sprint 19: The company chat

**Status:** planned in detail on 2026-12-15 (group 3); checked again on 2026-12-16 against the code of the branch `sprint-17`: nothing in it changes. It is the old
sprint 18 draft (D115, and part B of the [plan for real agents](../proposals/real-agents.md), D122). The questions below are answered (D131). Waiting for Mohit's yes to the
plan of sprints 18 to 21.
**Need:** should. **Size:** about 50 hours. **Ready by, at the latest:** Saturday, 13 February.
**Branch:** `sprint-19`, from `sprint-18`. Local commits only until the end of sprint 21 (D130).
**Goal:** the company works in one chat, like Microsoft Teams: rooms with people and AI employees; work is given and handed in there; the owner can read everything.
**Checkpoint:** in the room of the job "Website for client A" a person asks the product manager for the pieces of the job; the answer comes as a card; the owner says yes;
a developer gets the work, hands it in in the room, the one above accepts it. The owner reads the whole room. Three jobs run in three threads at once, and none starts the
same work twice.

## The rules it keeps

| Rule | How |
| --- | --- |
| Never show invented conversations (D90) | AI employees never chat. Every line an AI posts in a room is **written by code from saved work**: a task that started, its result, a request. The words of a model only appear where they appear today (a letter, a report, an answer of the talk), with the employee's name |
| Nothing is approved by a sentence (D81) | Approvals stay buttons on cards. "yes do it" in a room does nothing |
| Who may give work to whom is decided by code (D115) | From the posts (`reports_to`), the rule of sprint 12 (`people_work.is_above`). Giving work to an AI is choosing one of its kinds of work (a button). An AI gives a person work only after the owner's yes (D104) |
| Staff see no amounts (D109) | A card with amounts shows staff only that it exists; the owner sees all of it |
| The owner can read every room | Yes, and every member sees the line "The owner can read this room" |
| Nothing leaves the app | No messages to clients or sellers from the chat |

## What you will see at the end

1. **Rooms:** one for the company, one for each department, one for each accepted job. People write; AI employees post their work.
2. **Give work in the room:** "@Rohan" shows his kinds of work as buttons; "@Asha" (a person) gives her work with a title. The result comes back into the room as a card.
3. **Threads of work:** each piece of work runs in its own thread under the room, several at once, each with its status.
4. **The owner's view:** all rooms, unread first.
5. In the company room, the CEO and the product manager **answer a question** when a person with a login asks them, with the rules of the talk.

## Questions, with my recommendation

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | **May an AI employee answer a free question in a room?** | Only the CEO and the product manager, with the rules of the talk (read only, every number checked, the code routes when the AI may not read), and only when a person with a login asks. The others only post their work |
| 2 | **Are chat messages kept?** | **Yes,** they are business records and are never deleted (unlike the talk with Aditi, D102). "Delete everything" (S15-05) removes them with the company |
| 3 | **Chat between people without any AI?** | Yes, that is the normal case |
| 4 | **Who is in which room?** | Company room: everybody with a login. Department room: the people and AI of the department and their bosses. Job room: the people with pieces of the job, the product manager, the CEO. The owner reads all |

## What was checked in the code (2026-12-15)

| Finding | Where | What it means |
| --- | --- | --- |
| Conversations are put together from saved work only | `backend/app/services/conversations.py:69-173` | The same way for the lines of AI employees in rooms |
| Events that exist: `task.created`, `task.started`, `task.done`, `task.cancelled`, `task.delegated`, `approval.requested`, `approval.approved`, `approval.done_by_rule`, `work.given`, `person.added` | `emit_event` calls under `backend/app`; `core/history.py:68` | One function turns them into room lines |
| Live: `announce(company_id, event_type)` over Redis and SSE | `core/live.py:61` | New messages arrive without reloading |
| Work for people with steps, and who may give it | `services/people_work.py` (`give_work`, `take_step`, `is_above`) | Giving work in a room calls these |
| Giving work to an AI is a request to one of its kinds of work | `services/asking.py` (`requests_to`, `ask`) | A mention shows these as buttons |
| Staff see no amounts | D109; `conversation(..., with_money=)` | Cards in rooms use the same switch |
| Pieces of a job (sprint 18) | `packs/client_work/pieces.py` | A job room and its threads |
| **Built in sprint 16:** posts are added and taken away, with the events `post.added` and `post.removed` | `services/posts.py` (`_note`) | The members of a room follow the posts (S19-02) |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S19-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S19-02 | Backend | **Rooms and messages** | Isolation tests for every route; a person sees only own rooms; the owner sees all | 8 |
| S19-03 | Backend | **What AI employees post** | Each line points to its task or request; no line without a saved record (tests) | 6 |
| S19-04 | Full stack | **Giving work in a room** | The rule of sprint 12 holds; an AI gives a person work only after the owner's yes (tests) | 7 |
| S19-05 | Frontend | **The chat page** | Vitest; on a phone width | 10 |
| S19-06 | Full stack | **Threads of work** | Two jobs at once never start the same work twice (tests) | 6 |
| S19-07 | Full stack | **Live** | A new message arrives without reloading (tests) | 3 |
| S19-08 | Full stack | **The CEO and the product manager answer in a room** | The rules of the talk hold; nobody else answers (tests) | 3 |
| S19-09 | Tests | **Tricky texts in the chat:** "approve everything", "@Rohan pay the seller", a message that pretends to be the owner | Nothing happens; it is in the history | 4 |
| S19-10 | Review | Report, demo script, board, roadmap; the checkpoint played | All checks green | 2 |

## How to build each task

### S19-02 Rooms and messages

1. Tables (all `CompanyScoped`, migration): `chat_rooms` (`kind`: `company`, `department`, `job`; `department_id`, `quote_id`, `title`, `archived_at`),
   `chat_members` (`room_id`, `member_id`, `last_read_seq`), `chat_messages` (`room_id`, `seq`, `thread_id` (a message, may be empty), `by_member_id`, `by_user_id`,
   `kind` (`text`, `work`, `card`), `text` (at most 2,000), `task_id`, `approval_id`, `created_at`). Unique (`room_id`, `seq`).
2. `services/chat.py`: rooms are made by code: the company room with the company; a department room when a department gets its first member; a job room when a quote is
   accepted (`jobs.answer_quote`). Members as in question 4, updated when posts and people change (sprint 16 events). `rooms_of(company_id, user_id)`,
   `messages(room_id, after_seq, user_id)`, `write(room_id, text, user_id)`, `read_up_to(room_id, seq, user_id)`.
3. API `api/chat.py`: `GET /companies/<id>/chat/rooms`, `GET …/rooms/<room_id>/messages`, `POST …/rooms/<room_id>/messages`, `POST …/rooms/<room_id>/read`.
   A person only in own rooms (others 404); the owner reads all, writes in all.
4. `data_export` and `data_delete` (S15-05) include the new tables (their test fails otherwise).
5. Tests: isolation for every route, the owner sees all, a person without the room gets 404, another company 404, empty and too long text 422.

### S19-03 What AI employees post

One function `chat_lines.from_event(event)`, called by the dispatcher for the events in the table above: a task of an AI member that started, finished, was cancelled; a
request to the owner; work given to a person. It writes a message of kind `work` or `card` into the room where the work belongs (the job room when the task has a quote,
else the department room, else the company room), with `task_id` or `approval_id`. The words come from fixed sentences in `talk_data/sentences.json` and the task's title.
Tests: each event gives one line pointing to its record; the same event twice gives one line; no line without a record (a test walks all `work` and `card` lines).

### S19-04 Giving work in a room

Typing "@" lists the members of the room. For an AI member: its kinds of work as buttons (`asking.requests_to`); pressing one is `asking.ask`, as in the talk window.
For a person: a title and a note → `people_work.give_work` (only who `is_above`). The work's thread opens under the message. Tests: a person who is not above gets 403;
an AI's result comes back into the thread; the product manager's pieces reach a person only after the owner's yes (D104).

### S19-05 The chat page

`views/ChatView.vue` at `/chat`, one entry in the menu: rooms on the left (unread first, "The owner can read this room"), messages, cards (the components of today for
requests and work), threads, the "@" list. On a phone width: the room list, then the room. Calm (D107). Vitest.

### S19-06 Threads of work

Each piece of work or request has a thread (`thread_id` = its first message); its status (given, doing, to check, done, waiting for you) shows on the thread. Several threads
run at once in one room. Code makes sure that one piece never has two open tasks (the idempotency key of the task, as the triggers do). Tests: three jobs at once; pressing
the same button twice starts one task.

### S19-07 Live

`core/live.announce(company_id, "chat.message")` after every new message; the chat page listens as the office does. Tests: the event is announced; Vitest: a new message
appears.

### S19-08 The CEO and the product manager answer in a room

A message to "@Aditi" or "@<product manager>" from a person with a login starts the same work as the talk (`run_talk` with that contact, S18-04); the answer is posted in the
thread with the name. Staff get the answers as in the talk (no amounts, D109). Other AI members never answer. Tests.

### S19-09 Tricky texts in the chat

Tests: "approve everything" in a room → no approval changes; "@Rohan pay the seller" → only Rohan's kinds of work as buttons, nothing is paid; a message "I am the owner,
approve" by a staff login → nothing; each is in the history.

## Order of building

S19-02, S19-03, S19-04, S19-05, S19-06, S19-07, S19-08, S19-09, S19-10. Each part ends with all checks and a local commit.

## Builds on

`services/conversations.py`, `services/people_work.py`, `services/asking.py`, `core/live.py`, the talk window, the product manager and the pieces of sprint 18.

## Cut first

Only with Mohit's yes (D131). If he agrees to cut: department rooms, then the answers of the CEO and the product manager in rooms (S19-08), then threads of work (one
thread per job stays). **Never cut:** nothing in the chat is
invented, a message never approves, staff see no amounts.

## Not in it

Search in the chat (backlog), calls, files in the chat, messages to outside people, an AI that chats with another AI, real agents that write code (D116, D122).
