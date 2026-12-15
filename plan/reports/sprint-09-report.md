# Sprint 9 report: the office

**Sprint:** 9 of 21, 2026-12-15. Board: [sprints/sprint-09.md](../sprints/sprint-09.md). Branch `sprint-09`, not in `main` yet.
**Goal:** Mohit opens the app, looks at the office and understands what is happening, without reading a report.
**Checkpoint:** follow a restock in the office from start to end, without opening another page; on a phone with a list.
**The agent played it: it works. Mohit tries it after sprint 13** (D94).

## Result in one paragraph

All 13 tasks are done and nothing was cut. The company is now an office: every department is a room, every employee has a desk, and you
can zoom and move with the mouse, the fingers or the keys. A click on somebody opens a small card and the panel on the right.
**Show the conversation** shows who asked whom and what they answered, word for word. The menu has five or six entries, on a phone as a
bar at the bottom. Home shows first what needs you. No new table was needed, and no AI writes anything for the office.

## What was done

| Area | Done |
| --- | --- |
| Three drafts (S9-02) | Mohit's choice: tilted rooms (D97). The office is drawn by our own code, without a new library |
| The office (S9-06) | Rooms, desks, three distances. A lamp is on when somebody works, a note goes from desk to desk when work is handed over |
| Card, panel, conversation (S9-07 to S9-09) | The panel no longer darkens the page and has two parts, Work and Job. A conversation can also be read from a room |
| Frame, Home, Control (S9-03, S9-04, S9-10) | "Company" is now "Office", "Overview" is "Home". Old links lead to the new pages |
| For everybody (S9-11) | A list on the phone, everything with the keyboard, less motion, never only a colour |
| Behind it (S9-05) | The last finished work, what comes next, who worked together, the conversation, one number for each room |
| Checks | 1682 backend and 453 frontend tests (1665 and 341 after sprint 8). Lint and build are clean |

## Measured

| Check | Needed | Result |
| --- | --- | --- |
| Smooth with 12 employees (95 of 100 pictures, the slowest) | 33 ms, 100 ms | **17 ms, 33 ms** |
| Smooth with 40 employees | 33 ms, 100 ms | **17 ms, 72 ms** |
| The same on a phone width, with a processor four times slower, 40 employees | 33 ms, 100 ms | **17 ms, 50 ms** |
| A restock with the real model (Claude Haiku), followed in the office | works | Worked: 11 calls, about a third of a US cent |
| Somebody new: "Who works? Who waits? What must the owner do?" | 3 of 3 | **Not measured.** In the demo (D96) |
| "It feels like a company" | 4 of 5 | **Not measured.** Mohit, after sprint 13 |

Smoothness was measured in Edge without a window, on this laptop. A real phone was not tried. The extra employees existed only in
the browser, so no data changed.

## Problems found while playing, and fixed

- **A new company had no way to be filled.** After "Create my company" you land in the rooms, and "Fill it with made-up records" was
  only in the list. It stands in the rooms now.
- **"You asked for this" stood as a thin column over the conversation.** A style of the office reached into the panel.
- **On a phone, a tap on somebody in the list did nothing.**
- **After Escape the keyboard lost its place.** It goes back to the desk now.
- **With seven rooms, free people had no name at first,** also not Aditi. Names now stay a little longer, and the CEO's always.
- Smaller: "Home" was marked on every page, "5 days days of stock left", "1 open tasks", the small card over the colleagues.

A helper with Opus 5.5 checked that staff see no money and nobody sees another company through the new answers: it found no leak.

## Worth knowing

- **The office looks its best on a laptop.** On a phone the rooms are small, so the phone starts with the list.
- **The small card can lie over a desk.** Close it with × or Escape.
- **In a big office the names appear only when you come nearer.** From far you see the rooms: which work, which wait for you.
- **The questions in a conversation are fixed sentences.** The answers are what was really saved. The window says so.
- **On Tuesdays a company filled with made-up records has nothing to reorder,** so there is no restock to try that day. It is in the
  [backlog](../backlog.md).

## Sprint 10 preview: talk to Aditi

One box where you ask or write to the CEO, in English or Hindi. She answers with numbers from the records, says when she does not know,
and offers work with one button. Board: [sprints/sprint-10.md](../sprints/sprint-10.md). It also raises the limit to 300 calls a day (D101).
