# Sprint 28: What the company knows (files Aditi may read)

**Status:** planned on 2026-12-16 (group 4, [plan](../group-4-plan.md)). **Built only if Mohit says yes to question 15.** Check it again against the code of `sprint-27`
(or `sprint-26` if 27 was left out). Then **stop 2**.
**Need:** could. **Size:** about 36 hours. **Ready by, at the latest:** Sunday, 31 January.
**Branch:** `sprint-28`, from the sprint before. Local commits only (D146).
**Goal:** the owner keeps price lists, rules of the shop, how-tos and terms as files in the app, chooses for each whether the AI may read it, and Aditi answers from those
files with the file as her source.
**Checkpoint:** a sample company uploads "Return rule.pdf" and allows it; "What is our return rule?" gets an answer from it with "Check it: Return rule.pdf"; a second file that
is not allowed is never sent to a model (test of the prompt); a real company without the D68 agreement sends nothing; a deleted file is gone, also from the pieces.

## What you will see at the end

1. **Control → Files** (owner): upload PDF, TXT, MD or CSV (at most 2 MB each, 30 a company); each file with its department and a switch "The AI may read this" (off at first).
2. Aditi answers from the allowed files, names the file, and says "from your file" for what it holds (she does not check those numbers against the records; the file is the
   owner's own text).
3. Download a file; delete a file (it is really deleted, like the talk, D102, D145).

## What was checked in the code (2026-12-16)

| Finding | Where | What it means |
| --- | --- | --- |
| The gateway refuses a real company without the owner's agreement (D68) and sends samples only to Gemini (D27) | `backend/app/runtime/data_rule.py`, `backend/app/runtime/gate.py` | Files go through the same rule |
| The talk collects facts by code and gives sources ("Check it") | `backend/app/workforce/talk.py`, `backend/app/core/fact_check.py` | Pieces of files become one more kind of fact with a source |
| Imports read uploaded files in a request with size checks | `backend/app/services/importing.py`, `backend/app/api/importing.py`, `frontend/src/lib/readFile.js` | The same care for the upload |
| No file store exists yet; R2 is planned with the server (D5) | `plan/decisions.md` D5, `infra/deploy.md` | Files live in the database for now |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S28-01 | Plan | Board checked; `pypdf` added to `backend/pyproject.toml` (BSD licence, free) | Licence noted in the report | 1 |
| S28-02 | Backend | **Tables:** `company_files` (name, kind, size, department, `ai_may_read`, bytes) and `company_file_pieces` (text up to 1,500 letters, a full-text column with an index); migration | Isolation tests; nothing of another company is ever found | 5 |
| S28-03 | Backend | **Upload and reading** in a worker job (no model call): the kind by its first bytes, not by its name; PDFs at most 50 pages, no encrypted ones, a time limit; split into pieces | A broken or too large file is refused in plain words; nothing is run | 7 |
| S28-04 | Backend | **Aditi reads allowed files:** code finds the best 3 pieces (PostgreSQL full text, `simple` dictionary), removes phone numbers and e-mails, adds them with their names; sources | A file that is not allowed never reaches the prompt (test of the prompt text); D68 and D27 hold | 8 |
| S28-05 | Frontend | **Control → Files:** upload, the switch, department, download, delete with a question | Vitest; works on a phone | 6 |
| S28-06 | Backend | **Delete really deletes** the file and its pieces; one audit row with the name's length and the size, not the text | Test | 2 |
| S28-07 | Backend | **The export** includes the files; "delete everything" deletes them | Tests | 2 |
| S28-08 | Review | Report, board, demo script; the checkpoint; **stop 2**: all checks, the review of the stop, the list to try, then ask Mohit before pushing | All green | 5 |

## How to build the risky parts

1. **Never run anything from a file.** Only text is taken out. A file is sent back only as a download (`Content-Disposition: attachment`, the type found from its bytes),
   never shown as HTML.
2. **What reaches a model:** only pieces of files with `ai_may_read = true`, only when the gateway's data rule allows the company (D68, D27), at most 3 pieces and 4,500
   letters a question, with phone numbers and e-mails removed. The test builds a prompt with an allowed and a not-allowed file and reads the text.
3. **Cost:** about 1,500 more words in a question that uses a file (about $0.0002 with Haiku). Counted in the limits as every call.
4. **Staff:** no files in this sprint (owner only).

## Stop 2

As in sprint 24 (S24-09): all checks, `plan/reports/stop-2-review.md` with the list for Mohit to try (at most 60 minutes), then **ask Mohit** before pushing the branches of
sprints 25 to 28 and merging the last one into `main` (D146).

## Order of building

S28-01, S28-02, S28-03, S28-04, S28-05, S28-06, S28-07, S28-08.

## Cut first

Only with Mohit's yes: CSV and MD files (PDF and TXT stay), then the department of a file.

## Not in it

Files for staff; pictures and scans (a photo of a bill is in the backlog); a store outside the database (comes with the server); search over files for the owner (only Aditi
uses them); the AI writing into files.
