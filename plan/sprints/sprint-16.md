# Sprint 16: Your team, your way (draft)

**Status:** draft of 2026-12-15, **new content** after Mohit's review of group 1 (D112, D113). It takes the place of the old sprint 16 (a page for the business, now
"after the competition", see the [backlog](../backlog.md)) and takes most of the old sprint 18 (employees like plugins). The order of 16 to 19 is confirmed after the demo and
the first week online (D92); the details are planned with group 3 ([start-a-sprint.md](../start-a-sprint.md)).
**Need:** should. **Size:** about 50 hours. **Ready by, at the latest:** Tuesday, 26 January.
**Goal:** the owner puts the team together like apps on a phone: add, replace, teach, give skills, and choose how strong each one's AI is.
**Checkpoint:** the owner gives the CEO the strongest model and a stock keeper the cheapest, sees the price in credits before saying yes, and the next report
of each uses that model (visible in the control room). One employee is replaced and the open work goes on. A new hire gets a skill pack with one click.

**Added 2026-12-15 (Mohit's own try as a new owner, D124 to D129):** the plug-in team starts at the **creation of the company** (only the CEO is a must; sales, finance,
tech and the rest are chosen, or marked as people), the job card is **editable by the owner** (D125, this changes "Not in it" below), and the fault of D127 ("not allowed to read
this company") is repaired first. Group 3 plans all of this again; see [prompt-group-3.md](../prompt-group-3.md).

**Who asked for it:** Mohit (2026-12-15): a model for each role or employee, skills when hiring, the CEO explains where to change it. Before: employees like
plugins, "repair the instructions when an employee works badly" (Owner 2).

## What you will see at the end

1. On an employee: **"How strong is the AI"**: light, normal, strong, each with its price in credits. Only offered when the business uses Claude.
2. The CEO answers "how do I give one employee a cheaper model" with the page and the steps (the topic `model_for_employee` of sprint 14 becomes `available`).
3. **When hiring, the CEO asks which kind:** "Which kind of developer? Python, Java, …" and one click gives the skill pack.
4. **A page with all jobs that are ready,** "Add", "Replace" (the new one takes over the open work), "Change the job" with one click back.
5. **"Tell Aditi what was wrong":** she proposes what should change in the job, and you say yes or no.

## Tasks (draft)

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S16-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S16-02 | Backend | **A model level for each employee (D112).** `members.model_level` (`light`, `normal`, `strong`, null = as the routes file says). The routes file gets a section `levels`: for each level, the models of each tier (`claude_routes.json`: light = Haiku 5.5, normal = Haiku 5.5 with more thinking or Sonnet 5.5, strong = Sonnet 5.5 or Opus 5.5; names only in the JSON). `gateway.routes_for(tier)` becomes `routes_for(tier, level)`; the level comes from `TaskContext.member_id`. A file without `levels` (Gemini, the stand-in) offers no choice | Tests with the stand-in routes: each level picks its model; no level = today's behaviour; the data rule (D27, D68) is checked for the chosen route. No model name in Python code (a test greps for it) | 8 |
| S16-03 | Backend | **The price follows the level.** `credits_data/prices.json` gets `"levels": {"light": 1, "normal": 1, "strong": <factor>}`; `credits.hold` multiplies. The control room shows the level of each employee and the cost per level (`control_room.by_model` exists) | Tests: the strong price is booked once, given back after "no" (D105). A change of level needs the owner and is in the audit log. **Before any strong model is used for real, Mohit is told the price** (rule of the plan) | 4 |
| S16-04 | Full stack | **The choice on the employee** (`EmployeePanel.vue`): three buttons with the price, "only with Claude"; the topic `model_for_employee` in `talk_data/guide.json` becomes `available: true`. In the control room (left from S13-06): a page of the models with their price and which file of `models_data/` is used | Owner only; staff do not see it. Keys never on a page. Vitest | 5 |
| S16-05 | Full stack | **Skill packs (D113).** `skills_data/*.json`: a pack has `key`, `for` (people, AI or both), `label` ("Python backend"), `words` (at most eight, for `members.skills`) and, for AI employees, `also` = role files that `services/specs.get_job(role, also)` already knows how to add. Hiring (`services/hiring.py`, `HireBox.vue`) and the people card of sprint 14 ask "Which kind?" with the packs that fit the title, one click | Tests: a pack for people fills `skills`; a pack for an AI employee adds only lines that pass `EmployeeSpecDoc` and the company's hard limits (D63). No pack can add a tool or a limit that the job does not allow | 6 |
| S16-06 | Full stack | **The page with ready jobs, and "Add"** (old S18-02) | Only jobs that can really work here (D59). Two employees never remind the same customer (tests) | 6 |
| S16-07 | Backend | **Replace** (old S18-03) | Open work goes to the new one, nothing is done twice. More freedom is not inherited (D82) (tests) | 5 |
| S16-08 | Full stack | **Change the job** of a working employee (old S18-04) | Running work ends with the old job, the new starts after the practice run, one click back (tests) | 7 |
| S16-09 | Full stack | **"Tell Aditi what was wrong"** (old S18-05) | Her proposal changes only what a job may contain; nothing without a yes; it becomes a case in the measurement (tests) | 6 |
| S16-10 | Review | Demo script, CI, report | CI green | 3 |

## To decide at planning (group 3)

| Question | Recommendation |
| --- | --- |
| **Which models for which level?** | Light = Haiku 5.5 (today). Normal = Haiku 5.5 with `medium` thinking. Strong = **Sonnet 5.5** ($2 / $10, 20 times Haiku). Opus 5.5 ($4 / $20) only if Sonnet is measured too weak for the CEO |
| **What does strong cost in credits?** | Measured in this sprint with ten reports, then a factor (my guess: 10 to 20 times) |
| **Per role or per employee?** | Per employee, with "the same for all of this role" as one button |
| **The analyst, the buyer, the writer for social media** (old S18-06 to 08) | After the competition, unless an owner asks for one. They are new jobs, not what Mohit asked for now |

## Builds on

`gateway/routes.py` (`routes_for`), `gateway/__init__.py` (`_in_order`, `check_data_rule`), `services/credits.py` (`price_of`, `hold`), `services/specs.py`
(`get_job(role, also)`, `with_limits`), `services/hiring.py`, `hiring_data/work.json`, `members.skills` (sprint 12), the guide of sprint 14.

## Cut first

"Tell Aditi what was wrong", then "Change the job". **Never cut:** the price before the choice.

## Not in it

An owner writing a job freely; two versions of an employee side by side; shops where others offer jobs.
