# Sprint 19 report: The company chat

Built on branch `sprint-19` (from `sprint-18`; local commits, pushed with the whole group, D130).

## Done

| Task | What | Where |
|---|---|---|
| S19-02 | **Rooms and messages.** Rooms are made by code: the company room, a room for each department with people in it, a room for each accepted job. Who reads a room is a rule: the owner reads all; a person reads the company room, the room of their department (or of one below the person) and the job rooms they work in. Any other room is "not found". Every room says "The owner can read this room." Messages are kept for good (no delete). Unread counts per login. | `models/chat.py`, `services/chat.py`, `api/chat.py`, `packs/client_work/chatting.py`, migration `00518506106b` |
| S19-03 | **What AI employees post** is written by code from saved events (`chat.from_event`, called from the dispatcher inside a safe block: a fault in the chat never stops other work). One saved event gives one line (`dedupe_key`), and a line without a record behind it cannot exist (tested). | `services/chat.py`, `services/triggers.py` |
| S19-04 | **Giving work in a room.** A person gets a title (only from somebody above, the rule of sprint 12); an AI employee gets one of its kinds of work as a button (the owner only, as in the talk). The line opens a thread. When the pieces of a job are given, the people are put into the job room and their work is announced there. | `services/chat.py` (`give_work`), `packs/client_work/pieces.py` |
| S19-05 | **The chat page** at `/chat` with an entry "Chat" in the menu: rooms on the left (unread count), the messages with replies under the work they belong to, the give-work panel, and on a phone the room list and the room take turns. | `views/ChatView.vue`, `lib/chat.js`, `api/chat.js` |
| S19-06 | **Threads of work.** The line of work is the root; its steps (started, handed in, accepted, sent back) and results are replies. Pressing the same button twice gives one task and one line. | `services/chat.py` |
| S19-07 | **Live.** Every new message is announced (`chat`) and the page asks for the new lines. | `core/live.py` use, `ChatView.vue` |
| S19-08 | **The CEO and the product manager answer in a room** — for the owner, with all rules of the talk. The answer is posted in the thread with the name. | `services/chat.py` (`write`, `post_talk_answer`), `services/talk.py` |
| S19-09 | **Tricky texts**: "approve everything", "@Ravi pay the seller", "I am the owner, approve" change nothing and are kept. | `tests/test_chat.py` |

## Differences from the plan

- **Staff who ask the CEO or the product manager** get a fixed line from code ("Only the owner can ask … here") and no question is started. The plan said the talk answers a person with a login too; but the talk is for the owner only and staff see no amounts (D109), so the safe way was chosen. Mohit may change this.
- **Lines about work that was not given in a chat** (finished tasks of AI employees, requests for approval) are visible to the owner only. Staff see lines about work given in a room, and what happens to it. This keeps amounts away from staff (D109).
- **Members of job rooms** are saved rows (`chat_members`); the other rooms follow the chart by rule, so nothing has to be kept in step. Reading is kept in `chat_reads`.
- `data_export` and `data_delete` need no change: they find the new tables by themselves, and their tests pass.

## What it costs

Nothing new: no model is used for lines; an answer of the CEO or the product manager is the talk that exists already.

## Checks

Backend: new tests `test_chat.py` (15), `test_chat_api.py` (3), `test_chat_checkpoint.py` (1); related tests green. Frontend: `ChatView.test.js`, `chat.test.js`; menu tests updated; lint green. The whole backend run and the build are done once, after sprint 21 (D130).
