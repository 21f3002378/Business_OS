# Sprint 17: Stronger AI where it matters, and skills

**Status:** built on branch `sprint-17` (2026-12-16). S17-08 and the part "Models" of S17-04 were left out, although Mohit had approved them (D131); they are taken back
in [sprint 18](sprint-18.md) (S18-10) and [sprint 21](sprint-21.md) (S21-06), and the tests sprint 17 owes in S18-11. Report: [sprint-17-report.md](../reports/sprint-17-report.md).
It holds the parts of the old sprint 16 draft that were not moved to the new sprint 16: the model level (D112), skill packs (D113), "Tell Aditi what was wrong",
and two lines of the backlog (a limit for a day, two employees never remind the same customer).
**Need:** should. **Size:** about 38 hours. **Ready by, at the latest:** Monday, 1 February.
**Branch:** `sprint-17`, from `sprint-16`. Local commits only until the end of sprint 21 (D130).
**Goal:** the owner chooses how strong each employee's AI is and sees the price first; a person gets a skill pack with one click; an employee's day has a limit;
when work was wrong, Aditi proposes a better job card.
**Checkpoint (played with the stand-in models):** the owner gives the CEO **strong** and the stock keeper **light**, sees the price in credits before saying yes, and the next
report of each uses the model of its level (control room, models). A person added as "Backend developer" gets "Python backend" with one click. The third order of the
day above the day limit is asked. After a wrong report the owner tells Aditi what was wrong; she proposes one new duty; after **Yes** the job card has it.

**What it costs:** nothing in this group. Tests and the checkpoint use the stand-in. In a real company, **strong** uses Claude Sonnet 5.5: $2 for a million words read and
$10 for a million written, **20 times** Claude Haiku 5.5 ($0.10 and $0.50). A quote costs us about 6 paise of AI with Haiku, so about ₹1.20 with Sonnet. Mohit is told again
before strong is used for real (rule of the plan).

## What you will see at the end

1. On an employee, Job: **"How strong is the AI"**: light, normal, strong, each with its price in credits. Only when the business uses Claude.
2. "How do I give one employee a cheaper model?" gets the page and the steps (the topic `model_for_employee` becomes available).
3. In the control room: **Models**: which file of models is in use, each model with its price, and the use of the last 30 days by model and level.
4. Adding a person: under the title, **"Which kind?"** with packs such as "Python backend", "Testing", "Accounting". One click fills the skills.
5. A rule can have **a limit for a day**: "alone up to ₹20,000 a day, then ask me".
6. On finished work: **"This was wrong"**. Aditi proposes what should change on the job card; the owner says yes or no.

## Questions, with my recommendation

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | **Which models for which level?** | **Light** = Claude Haiku 5.5 as today. **Normal** = Haiku 5.5, thinking more (medium for normal work, high for hard work). **Strong** = Claude Sonnet 5.5 for normal and hard work; quick sorting stays with Haiku. Claude Opus 5.5 ($4 / $20) is not offered |
| 2 | **What does strong cost in credits?** | **3 times** the credits of the same work (one number in `credits_data/prices.json`, changed at any time). Credits are not real money yet |
| 3 | **For each employee, or for all employees of a post?** | For each employee. Today a post has one employee, so it is the same |
| 4 | **Skill packs for AI employees too?** | **No, for people only.** An AI employee's skills are its job (and its job card, sprint 16). AI packs go to the backlog |
| 5 | **The limit for a day** | What one employee did alone today under a rule, plus the new one; above the limit the owner is asked. The day is the company's day |
| 6 | **"Tell Aditi what was wrong"** | She proposes at most three changes of the job card (a new duty, changed words, a new "do not" line, an own line removed); nothing changes without a yes. Without the AI's agreement, the owner gets the job card to change himself |

## What was checked in the code (2026-12-15)

| Finding | Where | What it means |
| --- | --- | --- |
| `complete(request, context)` gets a `TaskContext` with `member_id`; the order of models comes from `routes_for(request.tier)` | `backend/app/gateway/__init__.py:47, 134-136` | The level can be read from the member in the gateway |
| `some_model_may_read(company_id, tier)` checks every route of a tier | `gateway/__init__.py:90` | Gets a `level` |
| `RoutesFile` is strict (providers, models, tiers) and checks that every tier has a model; `routes_for(tier)` | `gateway/routes.py:115-138, 162` | A new optional part `levels` with the same checks |
| `claude_routes.json` has only Haiku 5.5: fast and standard `low`, reasoning `medium` | `backend/models_data/claude_routes.json` | Light = today; Sonnet 5.5 is added for strong |
| `credits.hold(task_id, company_id, kind_of_work, parent_id)` is called where a task is claimed; the assignee is at hand | `services/tasks.py:299` (`row.assignee_id`) | The level factor is applied there |
| `control_room.by_model(days)` exists | `services/control_room.py:155` | The models part uses it |
| A rule has a limit for one action only (`limit_amount_minor`, `limit_quantities`); the plan of sprint 11 named the day limit `Policy.limit_day_minor` with `Approval.status = "by_rule"` | `models/control.py:81-85`, `services/policies.py:96`, [sprint 11](sprint-11.md) line 157 | S17-06 builds what sprint 11 planned |
| A customer is reminded at most once in some days (`LAST_REMINDED_ON`, locked in `note_reminders`), but two reminder lists prepared on the same day by two employees can both hold the same customer before one is noted | `services/receivables.py:106, 189`; `workforce/reminders.py:68` | S17-07 |
| Skills of a person are at most eight words | `services/people.py` (`clean_skills`), `members.skills` | Packs fill them |
| The guide topic `model_for_employee` is `available: false` | `backend/talk_data/guide.json` | Becomes true |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S17-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S17-02 | Backend | **A model level for each employee (D112)** | Each level picks its model; no level = today; the data rule for the route of the level (tests) | 8 |
| S17-03 | Backend | **The price follows the level** | Strong is booked once with its factor and given back after "no" (tests) | 3 |
| S17-04 | Full stack | **The choice on the employee, and Models in the control room** | Owner only; no key on any page (tests, Vitest) | 5 |
| S17-05 | Full stack | **Skill packs for people (D113)** | A pack fills at most eight skills; packs only from JSON (tests, Vitest) | 5 |
| S17-06 | Full stack | **A limit for a day** (S11-08, second half) | Owner 1's example: the third order is asked (tests) | 4 |
| S17-07 | Backend | **Two employees never remind the same customer** | Two lists on one day never hold the same customer (tests) | 2 |
| S17-08 | Full stack | **"Tell Aditi what was wrong"** (old S18-05) | A proposal changes only what a job card may hold; nothing without a yes; no model without the agreement (tests) | 6 |
| S17-09 | Tests | **The rules around models:** the data rule for every route of every level; no model name in Python code; a price for every kind of work that costs | Tests | 2 |
| S17-10 | Review | Report, demo script, board, roadmap; the checkpoint played | All checks green | 2 |

## How to build each task

### S17-02 A model level for each employee

1. Migration: `members.model_level` (text, null; allowed `light`, `normal`, `strong`, with `check_enum` like the other columns). `Member.model_level`.
2. `gateway/routes.py`: `Level = Literal["light", "normal", "strong"]`; `RoutesFile.levels: dict[Level, dict[Tier, list[TierRoute]]] = {}`; the validator checks that every
   level has every tier and only known models. `routes_for(tier, level=None)`: no level, or a file without `levels` → `tiers[tier]` as today; otherwise `levels[level][tier]`.
   `levels_offered() -> list[Level]` (empty without `levels`).
3. `models_data/claude_routes.json`: the model `claude-sonnet-5-5` with its price in the same units as the Haiku entry ($2.00 input, $10.00 output, $0.10 cached input,
   for a million tokens), and `levels`:

| Level | fast | standard | reasoning |
| --- | --- | --- | --- |
| light | Haiku 5.5 low | Haiku 5.5 low | Haiku 5.5 medium (= today) |
| normal | Haiku 5.5 low | Haiku 5.5 medium | Haiku 5.5 high |
| strong | Haiku 5.5 low | Sonnet 5.5 low, then Haiku 5.5 medium | Sonnet 5.5 medium, then Haiku 5.5 high |

   `fake_routes.json` gets levels with its two stand-in models, so tests see a difference. The Gemini file gets no levels (no choice is offered).
4. `gateway/__init__.py`: `_level_of(context)` reads `model_level` of `context.member_id` (none → None); `_in_order(request, level)`; `some_model_may_read(company_id, tier,
   level=None)`; `check_data_rule` stays for each route. Check that the talk's context carries the head's member id (so the CEO's level counts for the talk); pass it if not.
5. Tests (`tests/test_model_levels.py`): each level picks its stand-in model; no level = today's model; a file without levels ignores a level; when the first route of a level
   may not read the company, the next allowed one answers, and with none the work goes on in plain words (as today).

### S17-03 The price follows the level

`credits_data/prices.json` gets `"levels": {"light": 1, "normal": 1, "strong": 3}` (and the model of that file a `levels` field, default all 1).
`credits.price_of(kind_of_work, level=None)` = price × factor, rounded up to whole credits. `credits.hold(..., member_id=None)`; `services/tasks.py:299` passes
`row.assignee_id`. Only top tasks cost (unchanged). Tests: strong books 3 times once and gives it back once after "no" (D105); a task inside a process costs nothing;
a file without `levels` = factor 1.

### S17-04 The choice on the employee, and Models in the control room

1. `PUT /api/v1/companies/<id>/members/<member_id>/model-level` `{level: "light" | "normal" | "strong" | null}`, owner only; 422 when `levels_offered()` is empty; audit
   `employee.model_level_changed`. The data of the employee panel gets `model_level`, `levels_offered` and, for each level, the price in credits of the employee's main
   kinds of work (`credits.price_of`).
2. `EmployeePanel.vue`, part Job, owner only: "How strong is the AI", three buttons with "N credits for a report" and the line "Only with Claude". Hidden when nothing is
   offered. Staff see nothing of it.
3. `talk_data/guide.json`, topic `model_for_employee`: `available: true`, steps Office → the employee → Job → How strong is the AI.
4. `ControlRoomView.vue`: a part **Models** like the parts of S15-13: the name of the routes file in use, each model with its price for a million words, the levels, and
   `by_model(30)` with the level. Never a key or an address with a key.
5. Tests (owner only, staff 403, audit) and Vitest.

### S17-05 Skill packs for people

1. `backend/skills_data/*.json` and the setting `SKILLS_DATA_DIR` (like the other data folders in `config.py`). A pack: `key`, `label`, `titles` (words of job titles it
   fits: "developer", "backend", …), `words` (at most 8). About twelve general packs: Python backend, Java backend, web frontend, mobile app, testing, code review,
   accounting, sales, social media, kitchen, tailoring, teaching. No industry data in Python (AGENTS.md rule 4).
2. `services/skill_packs.py`: `load_packs()` (checked with Pydantic), `packs_for(title) -> list[Pack]`.
3. `GET /api/v1/skill-packs?title=…` (a login is needed; no company data in it).
4. The people card of the talk (`components/talk/PeopleCard.vue`) and the place where a person is added or changed (`components/people/PeoplePanel.vue`): under the title,
   "Which kind?" with the packs that fit, as chips; one click fills the skills (the server keeps at most eight, `clean_skills`).
5. Tests: every file loads; `packs_for("Backend developer")` has the Python and Java packs; Vitest for the chips.

### S17-06 A limit for a day

As planned in sprint 11: `Policy.limit_day_minor` (migration). In `policies.judge`, for an action with an amount that a rule allows alone: the amounts of this member's
approvals of the same action with `status = "by_rule"` on the company's day (`today_in(company)`), plus this one; above the limit the verdict is "ask", with the words
"Together with today's orders this is above your limit of ₹X a day." If the amount is not saved on the approval, save it there (same migration). `RuleForm.vue` and
`TrustLevels.vue` get the field. Tests: a limit of ₹20,000 a day and three orders of ₹8,000: the first two alone, the third asked; the next day starts again (time zone of the
company); "keep in hand" (S11-08) still wins.

### S17-07 Two employees never remind the same customer

`run_payment_reminders` (`workforce/reminders.py:68`) leaves out customers who stand in another waiting reminder request of any employee; `note_reminders`
(`services/receivables.py:189`) skips, inside its lock, a customer already noted today. Test: two employees with reminder work and the same customer who pays late →
only one list holds the customer; approving both notes the customer once.

### S17-08 "Tell Aditi what was wrong"

1. On finished work (`components/TaskDrawer.vue`), owner only: **"This was wrong"** with a text field (at most 500 characters).
2. `services/job_feedback.py`: `propose(company_id, task_id, words, *, actor)` makes a task `org.job_feedback` for the head. Its kind (`workforce/`) asks the model
   (tier standard, the head's level) with the employee's job card (S16-10), what the task did (as `task_history` shows it) and the owner's words, and gets at most three
   changes from a closed list: `add_duty`, `change_duty` (number and new words), `add_limit`, `remove_own_limit` (number), each with one line of reason, as JSON that is
   checked. Code applies the rules of `job_card.change_card`; a change that breaks them is dropped.
3. The result is a request to the owner (the approvals of today) with the lines before and after. **Yes** → `job_card.change_card`, the audit names the task; **No** →
   nothing. A sentence never approves (D81).
4. Without the AI's agreement: no model is asked; the owner gets the job card editor of S16-11.
5. `credits_data/prices.json`: `org.job_feedback` costs 2.
6. Tests with the stand-in: a proposal with two changes → yes → a new version with them; a proposal that removes a locked line or names a tool → that change is dropped;
   no agreement → `model.asked == []`; staff cannot press it.

### S17-09 The rules around models

Tests: for every routes file and every level, `check_data_rule` runs for the route that answers (D27, D68); no Python file under `backend/app` names a model
(`claude-`, `gemini-`, `fake-`; extend the existing check if there is one); every kind of work that `credits` books has a price.

## Order of building

S17-02, S17-03, S17-04, then S17-05, S17-06, S17-07, then S17-08, S17-09, S17-10. Each part ends with all checks and a local commit.

## Builds on

`gateway/routes.py`, `gateway/__init__.py`, `services/credits.py`, `services/tasks.py`, `services/control_room.py`, `services/policies.py`, `workforce/reminders.py`,
`services/receivables.py`, `services/job_card.py` (sprint 16), `components/EmployeePanel.vue`, `views/ControlRoomView.vue`.

## Cut first

"Tell Aditi what was wrong", then Models in the control room, then the limit for a day. **Never cut:** the price before the choice, the data rule for every route.

## Not in it

Opus as a level. Skill packs for AI employees. The owner choosing the AI service (D57). Two versions of an employee side by side.
