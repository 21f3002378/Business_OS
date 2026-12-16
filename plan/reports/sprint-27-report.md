# Sprint 27 report: tools you ask for

Built on 2026-12-16 on branch `sprint-27`. Nothing pushed.

## What is new

- A new post **Tool maker** (department Technology). Any business can add it under Control, Team.
- A page **Lists** (Control, Lists; staff reach it from My work). The owner writes what they want to keep track of.
- The Tool maker proposes a list on a normal request card: its fields, three made-up lines, a reminder if asked for, and who besides the owner sees it. **Nothing exists before the owner presses the button.**
- The list's page: add a line, change, put away, search, download as a CSV file. "Change the fields" asks again and makes a new version; a field that goes away keeps its values.
- A line whose date comes near shows on Home and in My work.

## How it stays safe

- The model makes one call and chooses from closed lists. `services/list_check.py` reads only the known keys, at most 20 fields, and refuses fields for passwords, PINs, OTPs, card numbers, CVV and Aadhaar (`talk_data/never_fields.json`). No code from a model runs.
- What is carried out after the yes goes through the same check again.
- A staff login sees a list only if its post was named, and never a field with an amount.
- Both tables are company scoped, so the data export and "delete everything" include them.

## Different from the board

- Reminders are worked out when Home or My work is opened, not by the daily tick. A day without the app loses nothing, and there is nothing to send twice.
- There is no field kind that links to a material or product (`link_good`): goods belong to a pack, and the core does not read packs.
- Asking is on the Lists page only, not also in the talk with the CEO.
- Lists are reached from Control and My work, not listed under their department in the office list.

## Checks

- 28 new backend tests, 8 new frontend tests; full runs of both (see the commit).
- New migration `e27a1c5d9b04` (two tables).
- Real browser, sample company, 1366 and 390 wide: Lists page, one list, the reminder on Home; no page errors, no sideways scrolling.
- **Not tried with the real model:** the proposal was tested with the stand-in model only.
