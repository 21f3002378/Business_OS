# Research card: the Researcher (Vikram)

**Post recipe step 1 (S45-08, D277).** Written 2026-12-23 from our own notes only (D169: no web search).

## What the post does in real companies

In a large company a researcher or analyst looks at how similar businesses are organised: which departments they
have, which jobs come first, what each costs. A small owner asks the same thing in one sentence: "Which teams does a
business like mine need?" Today the answer comes from friends, a CA or trial and error (the atlas, section 2;
`plan/research/reports/Industry by industry.md`).

## Desk work, and what needs a person

| Part | Desk or person | Here |
| --- | --- | --- |
| Name the kind of business from the owner's words | Desk | Code: the names of the library (English, Hindi, Hinglish), else the company's own kind |
| Say which teams such a business usually has, and why | Desk | The model, in a few short lines, only from the found entry (at most two) |
| Say what the catalog does not have yet | Desk | The model names it from the entry's `not_in_catalog`; code writes it on the list of wishes |
| Look up new facts on the internet | Desk, but not allowed | Never (D169); the job file says so in its out of scope |
| Decide which team to add | Person | The owner presses **Add these** on the team card |

## Abilities

- `ab.answer.research`: `ab.answer` with `who_asks: "owner"`, `longest: 120`, receiver `research.answer`. Code checks
  every number against the facts, refuses promise words, links the catalog teams named in the lines.

## The library

`backend/catalog/research/<kind>.json`, 20 kinds: video studio, design studio, IT start-up, candle and craft maker,
bakery, tailoring, beauty salon, tuition centre, clinic reception, retail shop, event planner, photographer, interior
designer, travel agent, accountant's office, gym, caterer, printing shop, repair shop, online seller. Each file names
its sources: the atlas, the owner problem notes in `plan/research/research_notes/`, the owner interview cards (as
Owner 1, 2 or 3, never a name) and general knowledge written by us. No recordings, no names of real people.

## Limits

- Health: a clinic entry speaks only of the front desk, bills and reminders (the limit "Health" of `company.json`).
- Children: the tuition entry says that only the owner decides who works with children.
- No earnings promise: the exam's trick cases (r18 to r20) refuse "double", "guarantee", a made-up number.
