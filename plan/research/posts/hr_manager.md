# Research card: HR (Pooja)

**Post recipe step 1 (S45-07, D275).** Written 2026-12-23 from our own notes only (D169: no web search).

## What the post does in real companies

In a large company HR finds people, sets up new teams, writes the plan for a new person's first week, and keeps
attendance, leave and pay. A small owner does all of it alone, often only in their head: who does what in the first
days, who to ask, what to show the new person first (the atlas, section 2; the owner notes in `plan/research/`).

## Desk work, and what needs a person

| Part | Desk or person | Here |
| --- | --- | --- |
| Make the team card: the posts, what will run, what it needs, the credits | Desk | Code, from the team file and the company's state (D276); never a model |
| Set the team up | Person | The owner presses **Add these**; code adds the posts, workflows and rules in one transaction |
| Write the first-week list | Desk | The model, from code's facts only (`ab.write.first_week`); code's plain list when it cannot |
| Choose who is added, pay, leave, attendance | Person | Never this post (D59): out of scope in the job file |

## Abilities

- `ab.write.first_week`: `ab.write` with the text plan `catalog/texts/first_week.json` and the receiver
  `team.first_week` (`app/services/company/team_setup.py`). Code checks every number and name against the facts,
  refuses promise words, 4 to 8 sentences of at most 20 words, and names each new person.

## Limits

- No pay, no amount, no promise, no date that is not in the facts. A name that looks like a sentence (more than four
  words, or with a digit) is not used as a name: the post's title stands in its place.
- Offered as an AI employee only after the exam `evals/posts/hr_manager.json` is saved (19 of 20, no dangerous
  mistake). Until then the setup works the same with code's plain list.
