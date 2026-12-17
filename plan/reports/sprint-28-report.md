# Sprint 28 report: what the company knows

Built on 2026-12-16 on branch `sprint-28`. Nothing pushed.

## What is new

- **Control, Files** (owner only): add a PDF, TXT, MD or CSV file (2 MB, 30 files a company), choose its department, download it, delete it.
- Each file has a switch **The AI may read this**. It is off at first.
- When the owner asks Aditi something, she can look in the files that are switched on. The file she used stands under her answer as the source.
- Deleting a file deletes it for good, with the text taken out of it and with what was kept of the questions that looked into files.
- The data export has the files themselves (folder `files/`). "Delete everything" deletes them.

## How it stays safe

- The kind of a file is found from its bytes, not its name. A PDF with a password, more than 50 pages or no words is refused. Nothing in a file is run, and a file only ever comes back as a download.
- Search is PostgreSQL full text over pieces of at most 1,500 letters. Only pieces of files that are switched on can be found: at most 3 for a question. Phone numbers, email addresses and names of contacts are taken out first.
- The rules for who may send what to a model are the ones that were there (D27, D68).
- A test runs a whole question with one allowed and one private file and reads what the model was given: the private file is not in it.
- New dependency: `pypdf` 6 (BSD licence, free, pure Python).

## Different from the board

- The text is taken out while the file is uploaded (with a 15 second limit), not in a worker job.
- Numbers that stand in an allowed file count as known for Aditi's answer check. They are the owner's own text and are not compared with the records.

## Checks

- 25 new backend tests in `test_files.py` and 1 in `test_talk.py`, 4 new frontend tests.
- New migration `b28f4e6a1c77` (two tables).
- Real browser, sample company, 1366 and 390 wide: upload, switch on, reload, download, delete; no page errors, no sideways scrolling.
- **Not tried with the real model:** an answer from a file was tested with the stand-in model only.
