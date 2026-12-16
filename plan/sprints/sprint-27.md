# Sprint 27: Tools you ask for (the safe Tech department)

**Status:** planned on 2026-12-16 (group 4, [plan](../group-4-plan.md)). **Built only if Mohit says yes to question 14.** Check it again against the code of `sprint-26`.
**Need:** could. **Size:** about 40 hours. **Ready by, at the latest:** Monday, 25 January.
**Branch:** `sprint-27`, from `sprint-26`. Local commits only (D146).
**Goal:** the owner asks for a small tool for the business (a list of vendors, a register of repairs, a visit plan) and gets it the way the outside review wanted from a
"Tech department": an AI proposes it, it is checked and practised, the owner approves it, and the department uses it. **No code written by an AI ever runs:** the AI only
chooses from closed lists and writes names; code builds and checks everything (D31, D46, D122, D144).
**Checkpoint:** "I need a list of my vendors with GST number, phone and the date of the next visit, and remind me two days before" gives a proposed list; code checks it;
the practice shows three made-up rows; after the owner's yes the list has its page under its department; a row with a visit in two days puts a line on Home on its day;
the owner can export it. A proposal with a field for a card number or a password is refused by code.

## What you will see at the end

1. A new AI post **Tool maker** in Technology. Adding it brings the department Technology to any business (an extension of D123, see question 14).
2. In the talk or on a new page **Lists**: "Ask for a tool". The Tool maker answers with a **proposed list**: its name, its fields and their kinds, which field names a row,
   an optional reminder, who may see it and who may change it.
3. **The check** (the "tester", by code) and **the practice** (three made-up rows, nothing saved), then **Approve** (D81: a press, never a sentence).
4. The list's page: a table, add, change, archive, search, export as CSV; every change in the history.
5. Reminders on Home and in My work on their day.
6. Asking again changes a list as a new version (fields are added or archived, never deleted while they hold data).

## What was checked in the code (2026-12-16)

| Finding | Where | What it means |
| --- | --- | --- |
| Templates can already define extra fields for a record type, checked by a service | `backend/app/core/extra_fields.py` (D20) | The field kinds and their checks start from there |
| A request card for the owner with Approve, Change, Reject | `backend/app/services/approvals.py`, `frontend/src/components/ApprovalCard.vue` | The proposed list is an approval |
| Every company-scoped table uses `CompanyScoped`; routes use `@company_access` and `scoped()` | `backend/app/models/base.py`, `backend/app/core/scope.py` | Two new tables follow them |
| The data export and "delete everything" | `backend/app/services/data_export.py`, `data_delete.py` | Lists must be in both |
| Practice runs save nothing | `backend/app/workforce/hiring.py:208-235` | The practice of a list is code only: no model call |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S27-01 | Plan | Board checked against `sprint-26` | Changes written | 1 |
| S27-02 | Backend | **The tables and the rules:** `custom_lists` (definition, version, department, who sees, who changes, archived), `custom_rows` (data checked against the definition); migration | Every write checks the data by code; audit; isolation tests | 7 |
| S27-03 | Backend | **The Tool maker:** role file, post in Technology, the kind of work `tech.design_list` (one call: only choices from closed lists and words) | The stand-in gives a proposal; an unknown kind or too many fields is dropped by code | 6 |
| S27-04 | Backend | **The check** (the tester) and **the practice** (three made-up rows) | Card numbers, passwords, OTP, Aadhaar and bank PINs are refused by a word list (test); nothing saved by the practice | 5 |
| S27-05 | Full stack | **The proposal card** and Approve, Change, Reject; a new version on change | Approve twice makes one list; Change asks again | 5 |
| S27-06 | Frontend | **The list page:** table, add, change, archive, search, CSV; under its department in the office list | Staff see a list only when their post may; no amount for staff unless the owner allows money fields for that post | 8 |
| S27-07 | Backend | **Reminders** on their day (the tick, once a day) | Once per row and day, also after a day off; Home and My work | 3 |
| S27-08 | Backend | **In the export and in "delete everything"** | Tests | 2 |
| S27-09 | Review | Report, board, demo script; the checkpoint in the browser; all checks | All green | 3 |

## How to build the risky parts

1. **What the AI may choose** (`tech.design_list`, tier `standard`): a name and a short purpose (words), at most 20 fields, each with a label (words) and a kind from the list
   `text`, `long_text`, `number`, `money`, `date`, `yes_no`, `choice` (with up to 12 options as words), `phone`, `link_contact`, `link_good`, `link_member`; the field that names
   a row; one reminder (a `date` field and a number of days before, from 0, 1, 2, 3, 7, 14); who may see and who may change (keys of posts of this company). Nothing else
   is read from the answer. No formulas, no scripts, no HTML, no addresses.
2. **The check** (`backend/app/services/list_check.py`): the limits above; labels unique, 1 to 40 letters; a word list (`backend/talk_data/never_fields.json`) refuses fields
   for passwords, PINs, OTPs, card numbers, CVV, Aadhaar and similar; money fields are whole paise; posts must exist; the department is one of the fixed names. The owner reads
   every refusal in plain words.
3. **The rows:** `custom_rows.data` is JSON, checked by code against the definition on every write (kinds, lengths, choices, links that exist in this company); an archived
   field keeps its old values and takes no new ones; nothing is ever deleted except by "delete everything" (`plan/conventions.md`).
4. **The AI reads lists** only in a later step, if Mohit wants it (not in this sprint): the Tool maker never writes rows.
5. No barcode scanning in this sprint (a later small step: the phone's camera reads a code into a text field).

## Order of building

S27-01, S27-02, S27-04, S27-03, S27-05, S27-06, S27-07, S27-08, S27-09.

## Cut first

Only with Mohit's yes: S27-07, then the CSV export of S27-06, then versions (a change then makes a new list).

## Not in it

Code, pages or apps written by an AI; connections to other apps; the AI writing rows; formulas; a coding agent (after the competition, D122).
