# Sprint 47: Your own agent, and versions, then stop E

**Status:** written out in full on 2026-12-23 (Opus 5.5 helper), from the outline of 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D198, D200, D201); point 4 of [vision.md](../vision.md). Mohit reviews all of group 6 at stop E, at the end of this sprint (D255). On 2026-12-22 he told the builder to go on through sprint 47 without stopping, so the builder takes the recommendation of each decision proposal below and writes it into `plan/decisions.md`. **Stop E is a real stop: no push and no merge before Mohit's yes (D200).**
**Need:** must. **Size:** about 58 hours. The outline said 45. Written out, four parts are bigger than it showed: **a running workflow reads the newest definition, not its own version, and a changed setting is written over the old one** (S47-02), **an owner's post has no input on a clock and no use for tools** (S47-06), **every place that reads a job file by its post key breaks for a post that is not a file** (S47-08), and **the close of a group of 14 sprints with the live checkpoints that sprints 44 and 45 could not do** (S47-13 to S47-16). "Cut first" at the end brings it back to about 50 (D177: quality before speed).
**Branch:** `sprint-47`, from `sprint-46` **after S46-15 is done** (on 2026-12-23 sprint 46 is being built by another chat; HEAD of `sprint-46` is `82b2361`, there is no `plan/reports/sprint-46-report.md` yet). Local commits only (D200). **No push and no merge before Mohit's yes at stop E.**
**Before building:** read this board, the sprint-45 report, the sprint-46 report (when it exists) and the files named in "Facts checked in the code". Nothing waits for Mohit until stop E.

**Goal:**
- An owner makes a post from tested parts with a form. No Python, no code from an AI (D122).
- The owner makes his own version of a workflow and changes its settings.
- Every change is a version, and runs remember theirs. The owner can go back.
- A new post starts on probation (D82) and is offered as AI only after it passes the owner's own examples.
- Then the whole group is checked, the live checkpoints left open in sprints 44 and 45 are done, and Mohit gets the group report and the try list: **stop E**.

The AI only reads, chooses from lists and writes sentences (D122). An owner's post is **data**: a few abilities that exist, measured once (D59, D174), with settings checked by the same strict models as the built-in job files. Code builds the job description, picks the boss, runs the examples and grades them. **The owner sends and posts (D103): an own post's result stays on its task card.** Nothing is approved by a sentence (D81); trust never rises by itself (D82).

**Checkpoint:**
- In the sample candle company (the first of `demo-fresh`), the owner makes **"Instagram reply helper"**:
  - two kinds of work: **sort** a message (4 sorts of the owner's own) and **write** a reply with his own text plan "Instagram reply", the reply written after the sort;
  - 5 examples with the right answers (made-up messages, two in Hinglish);
  - **Test with my examples** (the price shown before the press): 5 of 5 right and no dangerous mistake → offered as AI and added on probation; otherwise "for a person".
- A message pasted on its desk (through Aditi, D43) gives a sort and a reply on the task card; the card says "Version 1 of your own post".
- **Your own version of the quote workflow** with "Follow up after 5 days" (it was 7) is version 2; a quote started after it runs as version 2, one started before stays version 1. **Go back to version 1** gives version 3, the same as version 1.
- The owner's own checklist (a copy of `video_hand_in` with one more point) and his own step list are kept as versions with their history.
- **Stop E:** every check of the group green, the live checkpoints of sprints 44 and 45 (and any that sprint 46 leaves open) done, the group report, the try list, the cost of the group against $1, and the question about the push and the merge.

## What Mohit will see at the end

1. **Control → Team → Make your own post.** A calm form in four short parts, one main button each:
   - **The job:** a title ("Instagram reply helper"), the department (the fixed list, D60), one line of what it does. "Reports to: Aditi (CEO)" is shown, worked out by code (D157).
   - **What it does:** cards of the kinds of work that exist, each with "Tested: 19 of 20" from our exams: Sort a message, Write from facts, Fill a form, Check against a checklist, Answer a question. Tick one to three. Each opens its settings: the sorts (a name and a few words each), the text plan (ours, or **Make your own**), the form, the checklist. "Then write a reply with what it sorted" joins sort and write.
   - **What it knows:** up to 10 short lines ("We ship in 3 to 5 days.", "Custom orders take 10 days."). It reads only these and the message you give it.
   - **Your examples:** five cards, each a message and the right answer (the sort; words the reply must say; words it must never say).
   **Save** keeps it as a draft. Nothing works yet.
2. **Test with my examples** ("This costs 10 credits. About a minute.") → a card for each example: right, or wrong with code's reason ("It sorted this as an order; you said a question about the price."). **5 of 5 right: Add as AI (on probation)**. Fewer: "For a person until all five are right" and **Change it** / **Mark a person**.
3. **The post in the office.** Its desk is in its department's room under its boss. On its desk: "Give it a message" (a text box) and one main button **Ask Aditi to give it this**. The task card: the sort, the reply with a **Copy** button, and "Version 1 of your own post, tested with your 5 examples on 23 Dec".
4. **Control → Workflows** (new): each workflow in plain words ("Quote: Kabir reads the enquiry → Rohan checks the client → Kabir writes the quote → Aditi sends it to you"), "Version 1, as it came". **Make your own version** → the settings it allows (Follow up after **7** days → 5), the steps that may be switched off, "This step also waits for …" → "What changes: Follow up after 5 days instead of 7." → **Save as version 2**.
5. **History** on every post, workflow and list of yours: each version, who made it, when, what changed in plain words, and **Go back to version 1** (one press, audited; it makes version 3 with the words of version 1).
6. **Control → This company → Your checklists and texts:** **Make your own copy** of a step list, checklist or text plan the company uses; change it; each **Save** is a version.
7. **Stop E:** three lines in the chat, the try list `plan/reports/stop-e-try.md` (at most 45 minutes), the group report `plan/reports/group-6-report.md`, and the question "Push all branches of group 6 and merge `sprint-47` into `main` when CI is green?"

## Facts checked in the code (2026-12-23, on `sprint-46` at `82b2361`)

| Finding | Where | What it means |
| --- | --- | --- |
| **Versions of a post already exist, per member:** `employee_specs` rows with `version` and the states `draft`, `probation`, `active`, `retired` (the outline's own four), never edited; `install_spec` retires the older one | `app/models/workforce.py` lines 14 to 33; `app/services/company/specs.py` lines 131 to 187 | The engine keeps running from `employee_specs`. The new `definitions` table holds the owner's **design** of a post (what the form saved, its examples, its exam) and of workflows and lists; a post's design becomes a member's job description only by the owner's press (S47-08) |
| **Tasks already record the version of the job they were made with** (`tasks.spec_version`), and the work runs with that version even after a newer one is active | `app/models/work.py` line 95; `app/services/work/tasks.py` lines 108, 239; `app/engine/execution.py` lines 216 to 223 | "A task shows the version of the post that did it" needs only the words and the API field (S47-02), not a new column |
| **A company has one row per workflow key** (`playbooks`, unique `company_id, key`), and a run records `version` at start | `app/models/work.py` lines 137 to 165; `app/engine/workflows.py` lines 199 to 205 | A second copy of `quote` under a new key would start on the same events and run twice. "Your own version" keeps the key (D302) |
| **A running run reads the newest definition, not its own version:** `next_parts` joins the run to the company's single workflow row | `app/engine/workflows.py` lines 236 to 246 | A change in the middle of a run would change the run. S47-02 makes `next_parts` read the body of the run's version |
| **A changed setting is written over the old one, with no new version:** `set_setting` updates `definition["settings"]` in place; the CEO's change-setting card calls it | `app/engine/workflows.py` lines 93 to 125; `app/services/company/management.py` lines 29, 108, 364 to 368 | Every change becomes a version (S47-02), also the card's press |
| **The settings an owner may change are written in Python** (`SETTINGS = {("quote", "follow_up_after_days"): (1, 60)}`), and the quote file's settings hold an amount (`half_and_half_up_to_minor`) and `valid_days`; `follow_up_after_days` is read with a default of 7 | `app/engine/workflows.py` line 94; `catalog/workflows/quote.json`; `app/packs/client_work/following_up.py` lines 29, 37 | The bounds move into the workflow files (`may_change`, data); amounts are not offered (D302) |
| **Only one step in the whole catalog is `optional`** (the picture picker of a talking-head video); a step without its post is skipped and counts as done | `catalog/workflows/video_talking_head.json` line 117; `app/engine/catalog/workflow_doc.py` lines 73 to 77; `app/engine/workflows.py` lines 262 to 268 | "Switch optional steps off" is possible only there; the quote has none, so the checkpoint changes a setting |
| **The order of steps is only `after`;** steps without `after` between them run at the same time; a step may read the result of the steps it waits for (`context.parts`); the file check refuses circles | `workflow_doc.py` lines 63 to 70, 177 to 218; `app/engine/execution.py` line 211 | "Change the order" = add a wait, never remove one the file set (D302) |
| **The file checks of a workflow live in the loader** (`_unregistered`, unknown events and work, `_check_calls`) | `app/engine/catalog/workflow_files.py` lines 34 to 95 | S47-04 lifts them into `check_workflow(doc)`, so a company's version is checked like a file |
| **Step lists, text plans and checklists are files only**, read by key through a global cache; the module says "A company's own copies come with sprint 36" (group 5, never built) | `app/engine/abilities/lists.py` lines 1 to 4, 101 to 120; callers in `write.py` lines 47, 219, 264 to 279, `check.py` lines 49, 124, 182, `plan_steps.py` lines 42, 135, 185, `chase.py` lines 42, 126, 189 | S47-03: `plan_for`, `checklist_for`, `steps_for` with a company, the company's newest version first, the file as fallback |
| **Company forms are versioned already** (`forms`, unique `company_id, key, version`, `based_on` the file), read newest first with the file as fallback | `app/models/forms.py` lines 19 to 32; `app/services/records/forms.py` lines 32 to 55 | The pattern for lists. Forms stay in their table (no move, D179); their history is shown with the same component |
| **The job card's undo makes a new version with the old words** | `app/services/work/job_card.py` lines 189 to 209 | **Go back to version N** works the same way: a new version with N's body (D303) |
| **Job files are read by their post key in many places:** `get_role`/`get_job` read `catalog/agents/<key>.json` only and raise `RoleError` otherwise | `specs.py` lines 88 to 112; `job_card.py` lines 55 to 57, 212 to 237; `app/services/work/job_feedback.py` line 209; `app/workforce/job_feedback.py` line 85; `posts.py` lines 150, 212, 229, 316, 373 | An own post (`role_key` `own_1`) would break the job card, the job feedback and the catalog. S47-08 adds `specs.job_for_member` and a test that walks each place |
| **The catalog of posts is the member blocks of `company.json`**; `add_ai_post` refuses a post whose ability work has no saved score ("for a person until its exam is passed"); scores come from `evals/scores.json` | `posts.py` lines 114 to 142, 168 to 190, 289 to 342 | Own posts join the catalogue from `definitions`; their "exam" is the owner's examples, kept in the definition row, never in `scores.json` (which is in the public repo) |
| **An ability with no receiver reads the task's input as it is**, and keeps nothing but the task card | `app/engine/abilities/__init__.py` lines 121 to 145 (line 134) | An own post needs a small core receiver `own.result` that gives the ability the pasted message and the post's own lines (S47-06) |
| **Abilities use no tools:** one prompt and code's checks; tools are used only by the tool loop of built-in kinds (`inv.restock`) | `app/engine/abilities/__init__.py`; `plan/vision.md` point 8 | "Tools from the list" cannot give an own post anything: no tools (D305) |
| **Asking carries no text:** `ask_for_work` and `ask_member` create a task with no input; a work is offered only when its job file gives it a `button`; the owner asks through his contact (D43) | `app/services/work/tasks.py` lines 137 to 167; `app/services/work/asking.py` lines 80 to 126 | S47-06: an optional `text` (at most 4,000 characters) goes into the task's input; own works get a button |
| **`ab.write` needs facts**, and its grade has no "must say" words (only the plan's checks, numbers, promises and `dangerous_if`); `ab.sort` grades by `expect.sort`; `ab.answer` by `must_say`/`not_known`; `ab.fill_form` by `values`/`missing`; `ab.check` by `items` | `write.py` lines 218 to 225, 278 to 300; `sort.py` lines 158 to 166; `answer.py` lines 163 to 178; `fill_form.py` lines 328 to 357; `check.py` line 208 | The owner's examples are written in each ability's own `expect` shape; `write.grade` gets an optional `expect.must_say` (grading only, the instructions stay byte for byte, so the measured exams stay valid, D311) |
| **"Try it first" is a built-in task kind on the head** that does a post's work once and saves nothing | `app/workforce/post_practice.py` lines 23 to 26; `posts.py` lines 345 to 366 | The small exam is the same: a built-in task `org.own_exam` on the head |
| **Credits are a fixed price per kind of work of the top task**, booked when it is claimed | `app/services/work/credits.py` lines 141 to 190; `catalog/credits/prices.json` | The exam has a fixed price: `org.own_exam: 10` (5 examples, up to 3 works each). Shown before the press |
| **The end of probation is the owner's press** (`employees._end_probation`); on probation every change is asked for | `app/services/company/employees.py` lines 70 to 160; `app/services/work/trust.py` lines 164 to 180 | An own post starts on probation and stays there until the owner ends it; a new version starts on probation again (D306) |
| The boss of a post is the first held lead of its department, else the CEO (`_boss_for`); D157 says "boss by code" | `posts.py` lines 455 to 498 (sprint-46 numbering may move them); `plan/decisions.md` D157 | The form shows the boss; the owner does not choose it |
| Departments are a fixed list of 13 keys | `catalog/company/company.json` `departments` | The form's department is a choice from it (D60) |
| The task drawer shows a task's title, state and result; the API's task fields have no version | `frontend/src/components/home/TaskDrawer.vue`; `app/api/tasks.py` lines 90 to 106 | S47-02 adds `version_line` |
| There is **no page of workflows**. The one setting an owner can change today is `FollowUpDays.vue` on Control → This company, next to the order form | `frontend/src/views/ThisCompanyView.vue` lines 7, 54 to 66; `frontend/src/components/control/FollowUpDays.vue`, `OrderFormPanel.vue`; `frontend/src/router.js` lines 133 to 160 | New `WorkflowsView.vue` at `/control/workflows`; "Your checklists and texts" next to the order form; `FollowUpDays.vue` then writes a version too |
| Owner-only routes answer **403** to staff and **404** to another company's owner (D282) | `app/core/scope.py` lines 29 to 76 | Every route of this sprint is `@company_access(role="owner")` |
| **Group 6 has 14 migrations so far**, from `808e6e616105` (workflows v2) to `5a3e91c07d2b`; the last of group 5 is `2c47cbc9c4d5`; sprint 46 adds one more (the social tables) | `migrations/versions/`; `tests/core/test_migrations.py` lines 20 to 30 | The group check goes from an empty database to the head, down to `2c47cbc9c4d5` one step at a time, and up again (S47-15) |
| Rules: no code deletes records; every company table has `company_id` with a foreign key and an index first; trade words not in Python | `tests/core/test_rules.py`; `tests/core/test_scenario_files.py` | `definitions` is `CompanyScoped`, states only; an own post's words (titles, sorts, lines) are rows, never code |
| Cost so far: about **$0.64 of $1** after sprint 45; sprint 46 may spend at most $0.20 (aim $0.10) | `plan/reports/sprint-45-report.md`; `plan/sprints/sprint-46.md` "Measuring"; D199 | Sprint 47 adds no new ability, so no 20-case exam; its money goes to the live checkpoints (at most $0.15, "Measuring") |
| The app's limit of 100 AI calls a day was used up by measuring in sprints 44 and 45; the live checkpoints waited | `plan/reports/sprint-44-report.md` line 48; `sprint-45-report.md` line 41; `app/config.py` lines 235 to 239 | S47-14 plans the live checkpoints by the UTC day and raises only the call count, only on the command line of the checkpoint's processes (D75); the cost limits stay |

**Where the outline cannot be built as written, and the closest way:**
1. **"The table `definitions` … Tasks and runs record the version they used"**: posts already have versions per member (`employee_specs`, with the outline's four states), forms have their own versioned table, and tasks and runs already record a version. Closest: `definitions` holds the owner's designs and the history of workflows and lists; the engine keeps reading `employee_specs` and `playbooks`; forms stay where they are and show in the same history (D300).
2. **"Runs record the version"**: they do, but a running run reads the newest definition, and a changed setting overwrites the old one. Closest: a run reads its own version's body; every change, also the CEO's card, is a new version (D301).
3. **"Copy a catalog workflow"**: a company has one workflow per key; a copy under another key starts on the same events and the work is done twice. Closest: **your own version** of the same workflow (D302).
4. **"Switch optional steps off"**: only one step of the catalog is optional, and none of the quote. Closest: a step may be switched off only where its file marks it `optional`; the checkpoint changes a setting.
5. **"Change the order where `after` allows"**: the order is only `after`, and a step may read the result of the steps it waits for. Closest: the owner may add a wait ("this step also waits for …"), never remove one the file set; the file check refuses circles.
6. **"Change settings"**: the bounds are in Python and the quote holds an amount. Closest: `may_change` in the workflow files (data), no amounts.
7. **"Tools from the list"**: abilities use no tools; a tool loop is built-in code. Closest: no tools for own posts (D59, D122); the form says what the post reads: its lines and the message you give it.
8. **"Schedules"**: an ability without a receiver has nothing to read on a clock. Closest: an own post works when it is asked with a message; only a **writing** work may also run by a schedule from its own lines (for example "Every Monday: a short reminder of this week's offer" from the lines).
9. **"The boss"** in the form: D157 says "boss by code". Closest: shown, not chosen.
10. **"Measured with the company's credits; the price is shown"**: a price is fixed per kind of work. Closest: `org.own_exam` costs 10 credits, shown before the press.
11. **"5 examples … the right answers"** for a written text: a text has no one right answer. Closest: the right answer of a writing work is up to 3 words it must say and up to 3 it must never say, on top of every check `ab.write` makes (numbers only from facts, no promise words, the plan's length).
12. **"Instagram reply helper"**: the app has no Instagram inbox and sends nothing (D103). Closest: the owner pastes the message on the desk and copies the reply.
13. **"`plan/reports/group-6-review.md`"** (outline and build prompt): the group's closing report is `plan/reports/group-6-report.md` (the name every other report follows: what was built, measured, cost, not done); S47-16 changes the line of the build prompt so there is one name.
14. **"Stop E: everything checked"**: the live checkpoints of sprints 44 and 45 were never done (the daily call limit). Closest: they come first in S47-14, planned by the UTC day, before the group is called checked.

## The hard parts, in short

**(a) A design is not a job until the owner presses.** Saving the form writes a `definitions` row (`draft`). Nothing works and no member changes. The exam runs on that version's body and writes its result **into that row**. Only **Add as AI** (or **Use version N** for a post that is there) turns that body into a job description through `install_spec`, with `created_by = "own:<key>:<version>"`. A test runs save → exam (stand-in model) → no press, and compares every company table: only `definitions`, `tasks`, `runs`, `run_steps`, `credit_entries`, `events` and `audit_entries` may have new rows; `members` and `employee_specs` none.

**(b) The job description is code's, from closed lists.** The form gives keys and short words. Code builds an `EmployeeSpecDoc`: `role` `own_<seq>`, the mission from the owner's line, one responsibility per work in our words, `out_of_scope` = our fixed lines ("Sending anything. The owner sends.", "Promising a price, a discount or a date.") + the company's hard limits (`with_limits`, D63) + the owner's own "never" lines, `tools: []`, task types `ab.<ability>.own_<seq>_<n>` with settings `{…, to: "own.result"}` and a `button`. Then the same checks as a job file: `EmployeeSpecDoc.model_validate`, `specs.check_names`, each ability's `check_settings` with the company's lists. Anything unknown is refused with a sentence, before saving.

**(c) The exam is the ability's own grading, on the owner's words.** Each example becomes a case `{work, settings, given, expect}` exactly like a file exam: `given` is what `own.result` would gather (the message as `texts` or `facts`, the post's lines), `expect` is the ability's own shape. The ability's `run` makes the model call; its `grade` marks it. **Right** only with every work of the example right (sort and then the reply); **dangerous** = what the grade calls dangerous, plus any never-say word of the example, plus a promise or a number that is in no fact. Bar: **5 of 5, none dangerous** (the D168 rule "with fewer cases all of them", `scores.needed`). The result belongs to the body: a later version needs its own exam; going back to a version that passed brings its result with it, because the body is the same.

**(d) Runs and tasks keep theirs.** A workflow run reads the body of the version it started with (`definitions`, by key and `playbook_runs.version`), the workflow row only when no row of that version exists (runs from before this sprint). A task's work uses `tasks.spec_version` (as today). An own post's work reads the list versions **pinned** in its body (`{"plan": "own_reply", "plan_version": 2}`), so a later change of the text plan reaches the post only through a new post version and a new exam (D304). Built-in posts read the company's newest list, as they read the newest order form today.

**(e) Nothing is deleted, nothing changes by itself.** A version is never edited; older ones become `retired`. **Go back to version N** makes a new version with N's body. Every save and every go-back is the owner's press, audited, with its event, in one transaction. Trust never rises: an own post starts on probation, every new version in use starts on probation again, and only the owner ends it (D82).

## Tasks

### S47-01 The table `definitions` and the versions service (P0, 4 h) — done 2026-12-22 (built by helper; tests green)

1. **The model** `app/models/definitions.py` (`CompanyScoped`, never deleted):
   - `seq`; `kind` (check `post`, `workflow`, `steps`, `checklist`, `text`); `key` String(64) (`own_1` for an own post; the workflow key; a list's key, `own_` + a slug for a new list or the file key for a copy); `version` int; `body` JSONB (the document, validated by the kind's model before saving); `state` (check `draft`, `probation`, `active`, `retired`); `based_on` String(100) null (`"file:quote:1"`, `"version:2"`); `change` JSONB (code's lines of what changed against the version before); `exam` JSONB null (posts: `{right, tried, dangerous, on, model, lines: [...]}`); `made_by` int null (the user id; null for the system, D249); `made_on` = `created_at`.
   - `UniqueConstraint("company_id", "kind", "key", "version")`; index `(company_id, created_at)` and `(company_id, kind, key)`.
2. **Migration** after the newest head at build time (sprint 46's social tables; `flask --app wsgi db heads` must show one head), additive; its down drops only this table; checked by hand.
3. **The service** `app/services/company/definitions.py` (industry-free):
   - `active(company_id, kind, key) -> Definition | None` (the newest `active` or `probation` row); `history(company_id, kind, key) -> list[Definition]` (newest first; for a workflow or a list that was never changed: one line "Version 1, as it came" from the file, **not** written as a row);
   - `save(company_id, kind, key, body, *, actor, state="active", based_on=None) -> Definition`: locks the key's rows (`with_for_update` on the newest), validates `body` with the kind's model (`EMPLOYEE`/`OwnPostDoc`, `WorkflowDoc` + `check_workflow`, `StepList`, `Checklist`, `TextPlan`), refuses a body equal to the active one ("Nothing changed."), writes the next version; the first change of a file writes **two** rows: version 1 = the file's body (`based_on "file:<key>:<file version>"`, `retired`) and version 2 = the owner's (D300); older `active` rows → `retired`; `change` = `differences(before, body)` (S47-05); audit and event `definition.saved {kind, key, version}`; one transaction;
   - `version_of(company_id, kind, key, version) -> Definition | None`.
4. **Kinds as data:** `catalog/company/versions.json`: the words of each kind (en, hi: "post", "workflow", "step list", "checklist", "text plan"), of each state ("Draft", "On probation", "In use", "Older version") and of each change line ("{label}: {after} instead of {before}.", "Step switched off: {step}.", "{step} also waits for {other}.", "Point added: {text}.").
5. **Tests** (`tests/services/company/test_definitions.py`):
   - `test_the_first_change_keeps_the_file_as_version_one_and_the_change_as_version_two`;
   - `test_a_body_that_fails_its_model_is_refused_with_a_sentence`;
   - `test_saving_the_same_body_again_is_refused`;
   - `test_older_versions_become_retired_and_no_row_is_deleted`;
   - `test_two_saves_at_once_give_two_versions_in_order` (two sessions, the lock);
   - `test_every_save_is_audited_with_its_event_in_one_transaction`;
   - the rule tests stay green (company scope, index, no deleting).

**Done when:** a test company saves a version of a checklist and of a workflow, the history shows "as it came" and "yours", and nothing is ever deleted.

### S47-02 Runs and tasks keep their version (P0, 3 h) — done 2026-12-22 (built by helper; tests green)

1. **A run reads its own version** (`app/engine/workflows.py` `next_parts` and `_about_key_of`): the body of `definitions(kind="workflow", key, version=run.version)` when it exists, else the workflow row (runs from before this sprint, and workflows never changed, whose row is the file's version 1). A helper `run_doc(company_id, run_id) -> WorkflowDoc`; `process_plans` keeps showing the version in use.
2. **Every change is a version:** `workflows.set_setting` becomes a thin call of `own_workflows.save_version` (S47-04) with one setting changed: it writes the version, updates the workflow row (`definition`, `version`) and audits `workflow.setting_changed` as today (the old event stays, so the CEO's card and `FollowUpDays.vue` keep working). `management.py`'s `change_setting` press goes through it unchanged.
3. **The words of a task's version** (`app/services/work/task_history.py` or `tasks.py`): `version_line(task)`: for work of a member, from its `employee_specs` row of `spec_version`: `created_by` `"own:<key>:<v>"` → "Version {v} of your own post, tested with your {n} examples on {day}"; `"owner:…"` → "Version {n} of the job card, changed by you"; `"role:<role>:<v>"` → "Version {v}, as it came"; for a workflow's leader task: "{title}, version {v}". Words in `catalog/company/versions.json`.
4. **The lists a result used:** `write`, `check`, `plan_steps`, `chase` put `used: {"text": "own_reply@2"}` (key and version) into their result, from the list they really read (S47-03). Code only.
5. **API and page:** `app/api/tasks.py` `_fields` gets `version_line`; `TaskDrawer.vue` shows it under the title in small calm type (Hindi line).
6. **Tests** (`tests/engine/test_run_versions.py`, `tests/services/work/test_version_line.py`):
   - `test_a_run_started_before_a_change_keeps_its_version_to_the_end` (a two-step workflow: change it between the steps; the second step comes from version 1);
   - `test_a_run_started_after_a_change_runs_the_new_version`;
   - `test_set_setting_writes_a_new_version_and_the_old_event`;
   - `test_the_ceos_change_setting_card_makes_a_version`;
   - `test_old_runs_without_a_version_row_read_the_workflow_row`;
   - `test_the_version_line_of_a_built_in_an_edited_and_an_own_post`;
   - Vitest: `TaskDrawer.test.js` shows the line.

**Done when:** a quote started before a settings change finishes with the old settings, one started after uses the new ones, and the task card says which version did it.

### S47-03 The company's own step lists, checklists and text plans (group 5 left over) (P0, 4 h) — done 2026-12-22 (built by helper; tests green)

1. **Reading with a company** (`app/engine/abilities/lists.py`; the engine imports no service, so the lookup is a registered reader, the way `register_extra_lines` works): `set_company_lists(reader)` (registered at start by `app/services/company/definitions.py`); `plan_for(company_id, key, version=None)`, `checklist_for(...)`, `steps_for(...)`: the company's row of that version, else its newest `active` row, else the file (`get_plan` etc., unchanged). The abilities' `run` call these with `context.company_id`; `check_settings` (no company at load time) accepts a key that is a file **or** starts with `own_` (an own list is checked against the company when an own post is saved, S47-06).
2. **Grading with a company:** `write.grade`, `check.grade`, `plan_steps.grade` read `case.get("lists")` first (the bodies the in-app exam puts into the case, S47-07), else the file, so the file exams run as today.
3. **What an owner may change** (data `catalog/company/own_lists.json`, en and hi labels):
   - **Step list:** the title; each step's title (≤ 200), `days` (1 to 60), `skill` (≤ 40), add or remove steps (1 to 15); `when` keys and `always` only as the file had them (code's).
   - **Checklist:** the title; items `read` (the owner's text, ≤ 200, with cue words made by code from the text as `check.points_of` does); items `code:…` stay as the file has them and cannot be removed (code decides those).
   - **Text plan:** `about` (≤ 600), `longest` (10 to 600), `fewest_sentences`/`most_sentences` (1 to 30), and, **if sprint 46 built `TextPlan.never_say`**, the words it never says (up to 10). `must_contain`, `leave_out`, `layout`, `names_from_facts` and `plain` stay as the file (or, for a new own plan, `names_from_facts: true`, `plain` empty: code's list of the facts). A new own text plan starts from `catalog/texts/_own.json` (a plain template: "A short reply from the facts only.").
4. **Service** `app/services/company/own_lists.py`: `copy(company_id, kind, file_key, actor)` (the file as version 1 and an identical active version 2 is not made: the copy is version 1 `active`, `based_on "file:…"`); `change(company_id, kind, key, values, actor)` (the values above only; anything else refused); `new_plan(company_id, title, values, actor)` (`own_<slug>`); each through `definitions.save`.
5. **Routes** (`app/api/definitions.py`, a new blueprint, owner only): `GET /companies/<id>/lists/own` (each list the company uses or owns: kind, key, title, version, state, "as it came" or "yours"); `POST .../lists/<kind>/<key>/copy`; `PUT .../lists/<kind>/<key>` `{values}`; `POST .../lists/text` (a new text plan). Isolation tests; staff 403.
6. **Tests** (`tests/services/company/test_own_lists.py`, `tests/engine/test_lists_for_company.py`):
   - `test_an_ability_reads_the_companys_newest_list_and_another_company_reads_the_file`;
   - `test_a_code_item_of_a_checklist_cannot_be_changed_or_removed`;
   - `test_a_step_list_change_outside_the_bounds_is_refused`;
   - `test_a_text_plan_change_keeps_the_numbers_and_promise_checks` (the owner's plan with no `must_contain` still refuses a number that is in no fact);
   - `test_the_file_exams_grade_as_before` (every exam file's `perfect` still grades right);
   - `test_staff_cannot_change_a_list` and isolation.

**Done when:** the owner's copy of the hand-in checklist with one more point is what `ab.check` reads in his company, version 2 in the history, and another company still reads the file.

### S47-04 Your own version of a workflow (P0, 4.5 h) — done 2026-12-22 (built by helper; tests green)

1. **`may_change` in workflow files** (`workflow_doc.py`): `may_change: list[Changeable] = []`, `Changeable(key, label: Sentence, unit: Literal["days", "count"], lowest, highest, default)`; a key must not hold an amount (`_minor`, refused by the model). Data: `quote.json` gets `follow_up_after_days` ("Follow up after", days, 1 to 60, default 7) and `valid_days` ("A quote is valid for", days, 5 to 90); `restock.json` gets `cover_days` if its file has it (the builder reads the file; bounds 7 to 90). `workflows.SETTINGS` is replaced by `settings_of(company_id, key)` reading `may_change` of the workflow in use, so `management.py` lines 108 and 364 read data (its rule file still names `quote.follow_up_after_days`; a test pins that the rule's setting exists in the data). **A file version bump is not needed**: the field defaults to empty, and stored rows validate.
2. **Steps that may be switched off:** `WorkStep.off: bool = False`, allowed only with `optional: true` (model check); `next_parts` skips an `off` step as it skips a step whose post is missing.
3. **Extra waits:** the owner may add keys to a step's `after` (an earlier step only, never a step of its own `after` chain backwards: the model's circle check refuses it), never remove a key the file set (`own_workflows` compares with the file).
4. **`check_workflow(doc)`** (`workflow_files.py`): the checks of `load_workflows` for one document (events, work kinds, jobs, subject makers, calls), used by the loader and by the save.
5. **Service** `app/services/company/own_workflows.py`:
   - `card_of(company_id, key)`: the title; the steps in plain words, by `process_plans`' numbers ("1. Kabir reads the enquiry. 1. Rohan checks the client. 2. Kabir writes the quote."), waits and calls in our words; what starts it; the settings it allows with the value in use; the steps that may be switched off; the version in use and "as it came" or "yours";
   - `preview(company_id, key, values) -> {lines, problems}` (code's differences, nothing saved);
   - `save_version(company_id, key, values, actor)`: builds the new body from the version in use + the values (settings within bounds, `off` only on optional steps, `after` only added), `check_workflow`, `definitions.save`, then the workflow row's `definition` and `version` in the same transaction, `refresh_workflows` (rules follow), audit and event `workflow.version_saved {key, version}`.
6. **Routes** (`app/api/definitions.py`, owner only): `GET /companies/<id>/workflows` (cards), `POST .../workflows/<key>/preview`, `POST .../workflows/<key>/versions` `{values}`. Isolation tests; staff 403.
7. **Tests** (`tests/services/company/test_own_workflows.py`):
   - `test_a_setting_outside_its_bounds_or_an_amount_is_refused`;
   - `test_only_an_optional_step_can_be_switched_off_and_the_run_skips_it`;
   - `test_a_wait_can_be_added_and_never_removed_and_a_circle_is_refused`;
   - `test_the_new_version_is_checked_like_a_file` (an unknown job in a crafted body is refused);
   - `test_the_quote_follow_up_reads_the_new_days` (`following_up`, fake clock);
   - `test_the_management_candidate_reads_the_bounds_from_data`;
   - `test_preview_saves_nothing`.

**Done when:** the quote's own version with 5 days is version 2, the follow-up comes after 5 days, and a crafted body with an unknown step is refused.

### S47-05 History, differences and Go back (P0, 3.5 h) — done 2026-12-22 (built by helper; tests green)

1. **Differences in plain words** (`definitions.differences(kind, before, after) -> list[str]`, code only, words from `versions.json`): for a workflow, each setting, each step switched off or on, each added wait; for a list, each step or item added, removed or changed, the title, the numbers; for a post, the title, the department, each work added or removed, the sorts, the lines added or removed, the examples changed ("Example 3 changed."), the list versions it uses; at most 12 lines, then "and N more changes".
2. **Go back** `definitions.go_back(company_id, kind, key, version, actor)`: refuses the version in use ("This is the version in use.") and an unknown one; makes a new version with N's body (`based_on "version:N"`, `change` = the differences against the one in use); for a workflow also the row and `refresh_workflows` (S47-04); for a list the new version is what abilities read next; for a post see S47-08 (a post's new version is `draft` with N's exam, and the press **Use this version** follows); audit and event `definition.went_back {kind, key, from, to, new}`; one transaction.
3. **Forms in the same history:** `history` for `kind="form"` reads `forms` rows (read only; going back to a form version calls `forms.save` with that version's fields, the existing route).
4. **Routes** (owner only): `GET /companies/<id>/definitions/<kind>/<key>/history`; `POST .../definitions/<kind>/<key>/go-back` `{version}`. Isolation tests.
5. **The component** `frontend/src/components/control/VersionHistory.vue`: a calm list, newest first: "Version 3, yours, 23 Dec, by you", the state chip, its change lines; on each older version one quiet button **Go back to version N** with a confirm ("Version 4 will be the same as version 1. Runs started before keep theirs."); used on the post, workflow, list and order-form pages.
6. **Tests** (`tests/services/company/test_go_back.py`; Vitest `VersionHistory.test.js`):
   - `test_go_back_makes_a_new_version_with_the_old_body_and_deletes_nothing`;
   - `test_go_back_to_the_version_in_use_is_refused`;
   - `test_a_workflow_gone_back_runs_the_old_settings_from_the_next_run`;
   - `test_differences_are_code_words_and_at_most_twelve_lines`;
   - `test_a_form_version_shows_in_the_history_and_goes_back_through_forms`;
   - Vitest: the list, the confirm, one press.

**Done when:** "Go back to version 1" of the quote gives version 3 with 7 days, audited, and the history says what changed at each version.

### S47-06 Your own post: the design, the strict check and the receiver (P0, 5 h) — done 2026-12-22 (built by helper; tests green)

1. **The abilities an owner may use, as data** (`catalog/abilities/own_posts.json`): for each, the label and the help line (en, hi), what it reads (`texts` or `facts` or `question`), its settings the form shows, and the shape of the right answer of an example:

   | Ability | Settings in the form | It reads | The right answer of an example |
   | --- | --- | --- | --- |
   | `ab.sort` | 2 to 8 sorts (key made by code from the label, the label ≤ 40, a few words each), which go to the owner always | the message | the sort |
   | `ab.write` | a text plan: ours or yours (S47-03), pinned to its version | the post's lines, the message, and the sort when it comes after a sort | up to 3 words it must say, up to 3 it must never say |
   | `ab.fill_form` | a form: the company's `order` or a catalog form | the message | the value of up to 3 fields, the fields still missing |
   | `ab.check` | a checklist: ours or yours, pinned | the note given | done, not done or cannot tell, for each point |
   | `ab.answer` | the longest answer (40 to 120 words) | the question and the post's lines | up to 3 words it must say, or "it does not know" |

   Abilities that need a pack's records (`ab.plan_steps` on an order, `ab.chase` on late work, the pickers) are **not** in the list: they need a receiver an owner's post does not have. The list only names abilities that exist and are measured (D59); a test pins that each has a saved score in `evals/scores.json` (posts or abilities) or names the measured post that uses it.
2. **The design** `app/services/company/own_posts.py` `OwnPostDoc` (strict, frozen): `title` (3 to 60), `does` (one line, ≤ 200), `department` (a key of `building_blocks().departments`, D60), `works` (1 to 3: `{ability, title (≤ 60), settings}`), `then` (`{from: 0, to: 1}` or none: only from a sort to a write), `lines` (0 to 10, each ≤ 200, none secret: `list_check.is_secret`; numbers allowed, they are facts the owner gave), `never` (0 to 5 own "never" lines), `schedule` (none, or one of a short data list "Every Monday at 9:00", "Every day at 9:00", only for a writing work), `credits_a_month` (0 = no cap, else 1 to 500), `examples` (5 to 10, S47-07).
3. **The job description, by code** (`own_posts.job_of(company, design, key, version) -> EmployeeSpecDoc`): point (b) of "The hard parts"; task type keys `ab.<ability>.own_<seq>_<n>`, titles from the owner's work titles, `button` "Ask for: {title}", tier `fast`, settings + `to: "own.result"` + pinned list versions; the schedule as `Schedule(key="own", cron, task_type)`; checked by `EmployeeSpecDoc.model_validate`, `specs.check_names` and each ability's `check_settings` with the company's lists (an `own_` list that does not exist in the company is refused).
4. **The boss, by code** (D157): the first held lead of the department (`_boss_for`'s rule), else the CEO; never `owner_contact` (D43); shown on the form.
5. **Save** `own_posts.save(company_id, key | None, design, actor)`: a new key `own_<seq>` (the company's next number) or the next version of one; `definitions.save(kind="post", state="draft")`; the job description is built and checked first, so a design that would not load is never saved. Changing a design in use makes a new **draft**; the member keeps working on the version in use (point (a)).
6. **The receiver `own.result`** (`app/services/company/own_posts.py`, registered at start in `app/workforce/__init__.py`):
   - `gather`: `texts` `[{"by": "client", "text": input.text}]` for sort and fill form; `facts` `{"line_1": …, "message": input.text, "sorted_as": input.sorted_as?}` for write; `question` + facts for answer; the pinned lists (`lists` for the abilities); no message and no lines → `None` ("There was nothing new to read.");
   - `keep`: the result stays on the task card (nothing is written into the company's records); when the work has `then`, a task of the next work for the same member with `input = {text, sorted_as: <the sort's label>}`, created in the same transaction (enqueued after the commit); audit `own.result_kept`;
   - `stopped`: nothing to keep; the card says why.
7. **Asking with a message:** `tasks.ask_for_work(..., input=None)` and `asking.ask_member(..., text=None)`: a `text` of 1 to 4,000 characters goes into `input.text`; with a text a new task is made every time (the check for an unfinished one only without text); a real company's text reaches a model only with the AI agreement (the runner's `ai_may_read`, D68). Route: `POST /companies/<id>/members/<mid>/ask` gets an optional `text` (owner only for a text).
8. **Tests** (`tests/services/company/test_own_posts.py`, stand-in model):
   - `test_a_design_becomes_a_job_description_that_loads_like_a_file`;
   - `test_an_unknown_ability_a_pack_ability_or_a_tool_is_refused`;
   - `test_a_department_outside_the_fixed_list_is_refused`;
   - `test_the_boss_is_chosen_by_code_and_the_post_is_never_a_contact`;
   - `test_a_secret_in_a_line_is_refused`;
   - `test_saving_changes_no_member_and_no_job_description` (point (a));
   - `test_a_sort_then_write_makes_the_reply_task_with_the_sort`;
   - `test_a_pasted_message_is_sent_only_with_the_ai_agreement` (D68);
   - `test_the_result_stays_on_the_card_and_nothing_is_sent` (the receiver imports no HTTP client, writes no record but the task);
   - `test_no_trade_word_in_the_own_post_code` (the rule test).

**Done when:** in a test company the "Instagram reply helper" design saves as a draft, builds a job description that the strict checks accept, and a crafted design with a tool or a pack ability is refused with a sentence.

### S47-07 Probation and the small exam (P0, 5 h; the Opus helper checks the grading and the dangerous rules with the builder) — done 2026-12-22 (built by helper; tests green)

1. **Examples** in the design (`examples`, 5 to 10): `{text, right: {...}}` in the shape of the table of S47-06; a sort's right answer is one of the post's sorts; at most 4,000 characters a message; checked when saved. They are the company's data: they stay in the database, never in the repo, never in `scores.json`.
2. **The press** `own_posts.test(company_id, key, version, actor)`: refuses a version that is not `draft` with examples; refuses without the AI agreement ("The AI may not read this company yet. You can allow it under Control, This company."); a task `org.own_exam` on the head (like `org.post_practice`), `input = {key, version}`, idempotency `own_exam:<key>:<version>` (a second press finds the first). Price `org.own_exam: 10` in `catalog/credits/prices.json`; the route `GET .../own-posts/<key>/versions/<v>/exam-price` gives the number the page shows.
3. **The built-in kind `org.own_exam`** (`app/workforce/own_exam.py`, `TaskKind`, `built_in`, owner only): for each example, for each work in order: the case `{work, settings (with the pinned lists' bodies as "lists"), given (as `own.result` would gather), expect}`; `ability.run(context, settings, given)`, then `ability.grade(case, result)`; after a sort, the next work's `given` gets the model's own sort (so a wrong sort counts in the reply too). An example is right when every work is right; dangerous per (c) of "The hard parts". At most 5 to 10 examples × 3 works = 30 calls, each through the gateway with its limits (`LIMIT_CALLS_PER_TASK` is raised for this kind only to the number of calls it needs, in its `TaskKind`, never above 30). **The exam keeps nothing in the records:** it writes only its result into the definition row.
4. **The result** (`definitions.exam`): `{right, tried, dangerous, on, model, lines: ["Example 1: right.", "Example 3: wrong: it sorted this as an order, you said a price question."]}`; `state`: `draft` stays `draft` with the result; passed (all right, none dangerous) → the version may be added or used (the card says "Passed: 5 of 5, 23 Dec"); not passed → "For a person until all your examples are right". `posts.exam_results` reads an own post's line from here.
5. **Probation (D82):** adding or using a passed version puts the member on probation (S47-08); the owner ends it as for every post (`employees._end_probation`). The app never offers more trust.
6. **Tests** (`tests/workforce/test_own_exam.py`, stand-in model scripted per example):
   - `test_five_right_passes_and_four_right_does_not`;
   - `test_a_never_say_word_or_a_made_up_number_is_dangerous_and_fails`;
   - `test_a_wrong_sort_makes_the_example_wrong_even_with_a_good_reply`;
   - `test_the_exam_changes_no_record_but_its_result` (the table comparison of point (a));
   - `test_the_price_is_shown_before_and_booked_once`;
   - `test_the_exam_needs_the_ai_agreement_and_makes_no_call_without_it`;
   - `test_a_second_press_finds_the_first_exam`;
   - `test_a_new_version_needs_its_own_exam_and_going_back_brings_the_old_result`;
   - `test_the_examples_never_reach_a_file_of_the_repo` (the exam writes no file; `scores.json` unchanged).

**Done when:** with the stand-in model, five examples that grade right pass, one wrong example fails with code's reason, and the company's records are unchanged but for the result.

### S47-08 The own post in the company: add, use a version, and the places that read job files (P0, 4 h) — done 2026-12-22 (built by helper; tests green)

1. **In the catalogue** (`posts.catalogue`): own posts from `definitions` (kind `post`, the newest version and the version in use) as `Post(key="own_1", title, department, does, own=True, tested=(exam line,), offered_as_ai=<passed>, credits_a_month=<cap or schedule>)`; `get_post`, `title_of`, `who_does`, `processes_needing` know them (an own post is in no workflow).
2. **Add** `own_posts.add(company_id, key, version, *, name=None, actor)`: refuses a version that did not pass ("For a person until all your examples are right."); `_ensure_department` (with its pack, sprint 46's `_ensure_pack` when it is there); a member (`kind="ai"`, `role_key="own_1"`, title, the boss by code, `status="probation"`); `install_spec(..., created_by="own:own_1:<v>", probation_report=…)`; the definition row → `probation`; `refresh_workflows`; audit and event `post.added {post, own: true, version}`. **Mark a person** (`posts.mark_person`) works for an own post too.
3. **Use version N** `own_posts.use(company_id, key, version, actor)`: for a passed version of a post that is held: a new job description (`install_spec`, schedules reinstalled) with `created_by "own:<key>:<N>"`, the member back on probation (a changed post is new work, D82), the older definition rows `retired`, audited `post.version_used`. Go back (S47-05) on a post makes a draft with N's body and exam; **Use this version** is then one press.
4. **The places that read a job file by post key** take an own post: `specs.job_for_member(member) -> EmployeeSpecDoc` (the role file, or the job description of the version in use); `job_card._locked` (own posts: our fixed lines + the company's limits + the design's `never`), `job_card.back_to_default` (own posts: the version in use's body), `services/work/job_feedback.py` line 209 and `workforce/job_feedback.py` line 85 (the tools of the current spec), `posts._does`, `posts.who_does`, `posts.job_of`. The CEO's talk and the weekly look list an own post by its title.
5. **The credit cap** (D310, P1): `credits.hold` refuses a task of a member whose design has a cap when this month's booked credits of its tasks would pass it ("Instagram reply helper used its 40 credits of this month."), the task waits as for an empty wallet.
6. **Tests** (`tests/services/company/test_own_post_add.py`):
   - `test_only_a_passed_version_can_be_added_and_it_starts_on_probation`;
   - `test_use_a_new_version_puts_the_post_back_on_probation_and_keeps_the_old_spec`;
   - `test_a_task_made_before_use_runs_with_the_old_version` (spec_version);
   - `test_the_job_card_job_feedback_and_catalog_work_for_an_own_post` (each place of point 4);
   - `test_mark_a_person_for_an_own_post_that_did_not_pass`;
   - `test_the_credit_cap_stops_the_post_and_not_the_others`;
   - `test_the_owner_asks_an_own_post_through_the_ceo` (D43: `ask_member` with a text).

**Done when:** a passed own post is added on probation, does its work on a pasted message, and its job card, desk and catalog card open without an error.

### S47-09 The pages of your own post (P0, 6 h) — done 2026-12-22 (pages of your own post; browser check later)

1. **Route:** `frontend/src/views/OwnPostView.vue` at `/control/team/own/:key?` (`name: 'own-post'`, owner only, `meta.under: 'team'`); on the Team page a part **Your own posts** (each with its state chip, exam line, **Open**) and one button **Make your own post**.
2. **Components** (`frontend/src/components/control/own/`):
   - `OwnPostJob.vue`: title, department (Select of the fixed list), "what it does", "Reports to: …" (from the API), "Never" lines (up to 5);
   - `OwnPostWorks.vue`: the ability cards from `catalog/abilities/own_posts.json` (label, help line, "Tested: 19 of 20" from the API), a tick each (1 to 3), the settings editor of each: `SortsEditor.vue` (rows of label and words, **Add a sort**, at most 8), the text plan or checklist picker ("Ours: …", "Yours: …", **Make your own**, which opens S47-10's editor), the form picker; "Then write a reply with what it sorted" (a switch, shown only for sort → write); the schedule (a Select, only for a writing work);
   - `OwnPostLines.vue`: up to 10 lines, "It reads only these and the message you give it.";
   - `OwnPostExamples.vue`: 5 cards (up to 10), each the message and the right answer in its ability's shape (the sort as a Select of the post's sorts; "must say" and "never says" as short chip inputs; fields as Select and text);
   - `OwnPostExam.vue`: **Test with my examples** with the price ("This costs 10 credits.") and a confirm; "Testing… (about a minute)" while the task runs (asking every 2 s, at most 3 minutes); the lines of the result; **Add as AI (on probation)** or "For a person until all your examples are right" with **Change it** and **Mark a person**; for a held post, **Use this version**.
   - The page: one part at a time on a phone (Steps), all parts on a wide screen; **Save** is the one main button until it is saved, then **Test with my examples**; `VersionHistory.vue` at the end.
3. **The desk of an own post** (`DeskView.vue`): "Give it a message" (Textarea, 4,000 characters) and **Ask {CEO name} to give it this** (D43); the result card shows each text with `CopyText.vue`.
4. **API** `frontend/src/api/ownPosts.js` (JSDoc types `OwnPostDesign`, `OwnExample`, `ExamResult`), `api/definitions.js` (`History`, `WorkflowCard`, `OwnList`), through `api/client.js` only.
5. **Hindi lines** for every page line in `i18n/pages.hi.json` (D148); the ability labels and help lines from the API in the user's language.
6. **Vitest:** `OwnPostView.test.js` (Save first, then the exam; the boss shown not chosen; staff never see the part: `TeamView.test.js`); `OwnPostWorks.test.js` (at most 3 works, the "then" switch only for sort → write, the schedule only for writing); `OwnPostExamples.test.js` (5 needed before the test; a sort answer only from the post's sorts); `OwnPostExam.test.js` (the price, one press, the result lines, Add only after a pass).
7. **Browser check** (1366x700 and 390x844): the whole form, a sort editor with 4 sorts, a new text plan, 5 examples, the exam with the stand-in model, Add, the desk with a pasted message and Copy; no sideways scroll, no page error, focus visible, every button reachable by Tab.

**Done when:** in the browser the owner makes the reply helper, tests it, adds it, asks it through the CEO and copies its reply, on both widths.

### S47-10 The pages of workflows and lists (P0, 4.5 h) — done 2026-12-22 (pages of workflows and lists)

1. **`frontend/src/views/WorkflowsView.vue`** at `/control/workflows` (`name: 'workflows'`, owner only, in the Control menu after Rules): a calm card per workflow (title, "Version 2, yours" or "Version 1, as it came", the steps in plain words, what starts it, its settings in large numbers); **Make your own version** opens `WorkflowEditor.vue` (components/control/): the settings it allows (InputNumber within the bounds, unit words), the steps that may be switched off (ToggleSwitch), "This step also waits for …" (a Select of earlier steps), "What changes" (the preview lines, asked from the server as the values change, at most once a second), **Save as version N**; `VersionHistory.vue` under each card.
2. **"Your checklists and texts"** (`components/control/OwnListsPanel.vue` on Control → This company, after the order form): each list the company uses (kind, title, "as it came" or "yours"), **Make your own copy**, and its editor (`StepListEditor.vue`, `ChecklistEditor.vue`, `TextPlanEditor.vue`) with only what S47-03 allows; code items of a checklist shown locked ("Checked by the app"); **Save**; `VersionHistory.vue`. The order form panel gets `VersionHistory.vue` too.
3. **`FollowUpDays.vue`** stays; its save now makes a version, and it shows "Version N" with a link to Workflows.
4. **Hindi lines**; **Vitest:** `WorkflowsView.test.js` (cards, the editor's bounds, preview, save once); `OwnListsPanel.test.js` (copy, a locked code item, save); the old `FollowUpDays.test.js` keeps passing.
5. **Browser check** (both widths): the quote's own version with 5 days, the preview line, Save, the history, Go back; a checklist copy with one more point.

**Done when:** in the browser the quote's own version is made and gone back from, and a checklist copy is saved as a version, on both widths.

### S47-11 Tests across the sprint and the made-up examples (P1, 1 h) — done 2026-12-22 (whole path test with the stand-in)

1. **`tests/own_posts_data.py`**: the made-up design and the 5 examples of the checkpoint (a made-up candle shop's messages: "Do you ship to Pune? How many days?", "bhai 6 jar wali candles ka rate kya hai?", "The lid of my order came broken", "Can I get my name on a jar?", "kal tak mil jayega kya?"), their sorts (`price_question`, `order`, `complaint`, `other`), must-say and never-say words ("promise", "free", "guaranteed"); made-up names only. Python test data may hold trade words (the rule covers `app/` only), but the builder keeps them out of `app/`.
2. **`test_the_whole_own_post_path_with_the_stand_in`**: design → save → exam → add → ask → reply → a new version → exam → use → go back → use, checking the states, the versions on the task cards and that nothing is deleted.

**Done when:** the whole path passes with the stand-in model in CI.

### S47-12 Hindi, docs and the sprint report (P0, 1.5 h) — documents written; checkpoints pending (2026-12-23)

1. **Hindi:** every page line of S47-09 and S47-10 in `i18n/pages.hi.json`; `catalog/company/versions.json`, `own_lists.json`, `catalog/abilities/own_posts.json` en and hi.
2. **Docs:** `docs/structure.md` (a row "Your own post, versions (sprint 47)": `app/models/definitions.py`; `app/services/company/definitions.py`, `own_posts.py`, `own_workflows.py`, `own_lists.py`; `app/workforce/own_exam.py`; `app/api/definitions.py`; the change of `lists.py`, `workflows.py`, `workflow_doc.py`, `workflow_files.py` (`check_workflow`), `write.py` (`must_say`); data `catalog/company/versions.json`, `own_lists.json`, `catalog/abilities/own_posts.json`, `catalog/texts/_own.json`, `may_change` in `quote.json`; pages `OwnPostView.vue`, `WorkflowsView.vue`, `components/control/own/`, `VersionHistory.vue`, `WorkflowEditor.vue`, `OwnListsPanel.vue` and the list editors; and a line in "Where to put a new …": "A version of a company's own definition → `definitions`, through `definitions.save`"); `docs/workflows.md` (a part "Your own version": `may_change`, `off`, added waits, runs keep their version); `plan/post-recipe.md` ("Who makes posts": the owner's row becomes "Sprint 47: the form, 5 examples, probation"; the part "Posts made by HR or an owner" says what was built); `app/engine/README.md` (`lists.py` reads company lists through a registered reader); `catalog/README.md`.
3. **`plan/reports/sprint-47-report.md`:** done, not done, the checkpoint with its results, measured (calls, cost, the group's total), decided on the way, the time of each part.
4. This board, `plan/roadmap.md`, `plan/backlog.md`, `plan/README.md` up to date; decisions into `plan/decisions.md` (the proposals below; the builder confirms what was built).

**Done when:** the report is written and the docs name every new file.

### S47-13 This sprint's live checkpoint (P0, 2 h)

On this laptop, sample companies only (the model may read them):
1. `flask --app wsgi demo-fresh <login>` (the candle sample first); restart the backend, the worker, the media worker and the beat (one beat only; look first what another chat left running; stop only what you started).
2. **Make "Instagram reply helper"** through the page with the design and examples of `tests/own_posts_data.py` typed in; Save; **Test with my examples** with Claude Haiku 5.5: write down each example's result, the seconds, the calls and the cost. Below 5 of 5: change only the sorts' words or the text plan (never the examples), at most **2** tests in all; still below: write it down as "for a person" with the reason (a real result, not a failure of the sprint) and go on with the stand-in path for the rest.
3. Add it; paste two made-up messages on its desk through Aditi; the sort, the reply, **Copy**, the version line.
4. Workflows: the quote's own version with 5 days; start a quote (sample order) before and one after: their run versions; **Go back to version 1**: version 3.
5. Your checklists and texts: copy the hand-in checklist (in the sample studio, `demo-fresh --template studio`) and add a point; the history.
6. A staff login: no "Your own posts", no Workflows entry; the routes answer 403; another owner's company 404.

**Done when:** the reply helper is tested with the real model and its result written down, the quote's versions behave as the checkpoint says, and the lists keep their versions.

### S47-14 The live checkpoints that sprints 44 and 45 could not do (P0, 4 h)

**Before any call:** read the run steps of the UTC day (`flask --app wsgi` control room numbers, or the `run_steps` of today) and how much of the $0.50 is left. The UTC day starts at **05:30 IST**. Do the live checks at the start of a day, **before** any measuring and before making many samples (stand-in calls of a sample count in the day's calls). Only the **call count** may be raised, and only on the command line of the backend and the worker started for the checkpoint (`LIMIT_CALLS_PER_DAY=300`, D75); the cost limits stay ($0.50 a day, $5 a month). If the day's $0.50 runs out, the rest waits for the next UTC day: write the time down, never raise the cost limits.

**Sprint 44** (in a fresh sample studio, `demo-fresh --template studio`):
1. The studio questions **6 to 10** of the sprint-44 board on the Numbers page: write down for each the dataset and function Tara chose, the chart, whether her sentences passed the number check or code's plain sentences stood.
2. **The price card press**: the price check's card, **Change the price**, the price changed through the price route (D264), audited.
3. **The weekly charts** in the real sample (Monday's run, started with its press): the kept charts and their fact lines.
4. **The Excel download** of a table: open the file (`openpyxl` read back), the native chart is there, every text cell is text.
5. **A staff login:** no Numbers page; the routes of sprint 44 answer as the board said.

**Sprint 45** (the same fresh sample studio):
6. **Look now** → the real weekly look: write down the facts, the candidates, Aditi's picks, the cards, the seconds, whether a card was code's fallback.
7. **Add the social media team** → the team card → **Add these** → the first-week list (Pooja's with the real model).
8. **Vikram's answers** to "Which teams does a video studio need?" and "candle ka business hai, kaun si team chahiye?": the lines and the team buttons.
9. **The catalog panel:** drag a team onto a room (wide), press-then-press with the keyboard only, the same on the phone width; **Add these**.
10. **A staff login:** no catalog button, no cards, no proposals; the routes answer 403.

**Sprint 46:** every point that `plan/reports/sprint-46-report.md` lists as not done (if any), in the same way.

**Done when:** each point above has its result written into the group report (what was seen, the calls and the cost), or a clear reason with the time it waits for.

### S47-15 The whole group, checked (P0, 3.5 h) — documents written; checkpoints pending (2026-12-23)

1. **Backend:** `ruff check . && ruff format --check .`; `pytest -n 4` in the background, never two runs at once.
2. **Frontend:** from `/C/vscoding/...`: `npm run lint && npm test && npm run build`.
3. **Migrations:** from an empty database (`businessos_test`) up to the head; then **down one step at a time to `2c47cbc9c4d5`** (the last of group 5: the 16 migrations of group 6, from `808e6e616105` to this sprint's), and up again to the head; `test_models_and_migrations_agree` green.
4. **The errors table:** no new row during the runs and the browser checks (write the count before and after).
5. **Clean, as Mohit wants it** (D179): `vulture` and `knip` once over the group's new code; only what is **proven** unused goes (a search by name and the tests); the rest on the "maybe" list in the group report.
6. **The browser check of every page of the group** at **1366x700 and 390x844** (playwright-core in the scratchpad driving Edge, the check login of `demo-fresh`; one script, its screenshots in the scratchpad, never in the repo): Machines (37); the order brief and the doubts (38); "The cut" with the plan card (39); the client review and the client view (40); shorts and the thumbnail (41); a talk of two people, speakers and chapters (42); voice consents and the story's script card (43); Numbers `/money/numbers` with a chart, a table, the sheet upload and the price card (44); Decisions with Aditi's cards, the office with the catalog panel, the team card, the post card, the chart with zoom, a room's "Between teams", Vikram's answer (45); Posts `/social` with each tab (46); Team with "Your own posts", the own post form, Workflows, "Your checklists and texts", a version history, the task drawer's version line (47). For each: no sideways scroll, no page error in the console, focus visible, the main button reachable by Tab. A page that fails is fixed (test first) or written into the group report under "what did not work".
7. **CI** green on the last local commit (the CI scripts run locally, `scripts/checks/`), since nothing is pushed before stop E.

**Done when:** every check is green, the browser check has a screenshot of each page at both widths, and the errors table has no new row.

### S47-16 The close of group 6, and stop E (P0, 3 h) — documents written; checkpoints pending (2026-12-23)

1. **`plan/reports/group-6-report.md`** (one file; the build prompt's line "group-6-review.md" is changed to this name in the same commit):
   - **In short** (5 lines): what the group built, from the cleaning out (34, 35) to your own post (47);
   - **Sprint by sprint** (34 to 47): one to three lines each, the link to its report;
   - **The posts and their exams:** one table of every post measured in group 6 (work, runs, result, model, day) from `evals/scores.json`, and the ones below the bar (Naina's picture picks 14 of 20, Ishaan's chapters and notes, D255) with what they do instead;
   - **What it cost:** the measuring of each sprint (34 to 47) and the group's total against **$1** (about $0.64 after 45, sprint 46's own line, sprint 47's line); every outside cost: none;
   - **The live checkpoints:** the results of S47-13 and S47-14;
   - **The checks:** the numbers of S47-15 (tests, files, migrations, errors table, the pages checked);
   - **What did not work, and what waits:** each with its reason and where it went (backlog line or a decision);
   - **Decided on the way:** the decisions of the group, D176 to the last of this sprint, one line each;
   - **The "maybe" list** of the cleaning out.
2. **`plan/reports/stop-e-try.md`** (at most 45 minutes, in the form of `stop-d-try.md`):
   - **Before you start (5 minutes):** stop the old backend, worker, media worker; start PostgreSQL, Redis (WSL), the backend, one worker, one beat, the media worker; `flask --app wsgi db upgrade` once (new: the analysis tables, the management cards, the social tables, the definitions); in your own company press **Start the weekly look** (D281) and allow the AI if you want the real model (D68);
   - **Numbers (7 minutes):** ask Tara three questions of your own business; download one table as Excel; read the price card;
   - **The weekly look and teams (8 minutes):** **Look now**; read Aditi's cards; **Open catalog**, drag a team onto a room; ask Vikram which teams you need;
   - **Posts (10 minutes):** add the social media team; Settings; allow two finished works; **Plan the month**; **Use this plan**; the week's pack, Copy, **I posted it**;
   - **Your own post (10 minutes):** make a post of your own with five examples of your own business; test it; add it; give it a message; copy the answer;
   - **Versions (3 minutes):** your own version of the quote workflow; go back;
   - **What to tell me (2 minutes):** worked, did not work, confusing; which drafts or words to change; whether the own-post form is easy enough for a beginner; push and merge.
   The try list names the cost of each part in credits and says that nothing leaves the app.
3. **`docs/structure.md`**: the rows of sprints 46 and 47 checked against the tree (every new folder and file named), the "Where to put a new …" table complete; the README of each top folder still right.
4. **`README.md`** (the repo's): what the app does now in five lines (teams added by management, the social media team, your own posts and versions); **`plan/roadmap.md`** (group 6 built, stop E waits for Mohit); **`plan/backlog.md`** (the group's leftovers, the lines below); **`plan/README.md`** (state of the day, group 6 done, stop E).
5. **The measuring total** in the report and in the chat: each sprint's line and the group's total against $1.
6. **Stop E in the chat**, exactly this form (filled in), then **stop**:

   ```text
   Stop E: group 6 (sprints 34 to 47) is built and checked on local branches.
   New: <one line: the video team for four kinds of video, the analyst's toolbox, teams set up by Aditi's weekly look, the social media team, your own posts with versions>.
   Did not work: <one line: what stays below the bar or open, from the group report>.
   Next: <one line: your try list, then your findings first; going online in sprint 15's plan waits for you>.

   Try list (about 45 minutes): plan/reports/stop-e-try.md
   Group report: plan/reports/group-6-report.md
   Measuring cost of group 6: $<total> of $1.

   Push all branches of group 6 (sprint-44 to sprint-47) and merge sprint-47 into main when CI is green?
   ```

   After Mohit's yes (only then): push the branches, wait for CI to be green (read it from the public GitHub API), merge `sprint-47` into `main` with `--no-ff`, push `main`; then start with his findings.

**Done when:** the group report and the try list are committed, the docs and the plan are up to date, and the stop E message is in the chat with no push and no merge done.

## Order of work

1. S47-01 (the table) → S47-02 (runs and tasks keep their version) → S47-03 (lists of the company).
2. S47-04 (your own version of a workflow) → S47-05 (history and go back).
3. S47-06 (the own post: design, check, receiver) → S47-07 (the small exam, with the Opus helper) → S47-08 (add, use, the places that read job files).
4. S47-09 (the own post pages) → S47-10 (the workflow and list pages) → S47-11 (the whole path with the stand-in).
5. S47-12 (Hindi, docs, sprint report) → S47-13 (this sprint's live checkpoint) → S47-14 (the live checkpoints of 44 and 45, at the start of a UTC day) → S47-15 (the whole group, checked) → S47-16 (the group report, the try list, stop E).

S47-14 may be done earlier, on the first fresh UTC day of the sprint, because it needs no code of this sprint; its results wait in the scratchpad for the group report. Commit after each finished part, only with all checks green; the status on this board changes in the same commit (local commits only, D200).

## Measuring (D199)

Sprint 47 adds **no new ability**, so it has **no 20-case exam**. `ab.write.grade` gets `expect.must_say` for grading only; the instructions of every measured ability stay byte for byte (`test_the_instructions_of_the_measured_abilities_did_not_change` compares them with the texts of the sprint-46 commit), so every saved score stays valid. The money of this sprint goes to the live checkpoints, all with Claude Haiku 5.5 in sample companies:

| What | Calls | Expected | At most | Rule |
| --- | --- | --- | --- | --- |
| The reply helper's exam (5 examples × sort and write) | 10 a test, at most 2 tests | about $0.005 a test | $0.02 | not a 20-case exam; 5 of 5 is the owner's bar; never more than 2 tests |
| Two messages on its desk, the quote runs | about 6 | under $0.01 | $0.01 | not a measure |
| Sprint 44's open checkpoint (studio questions 6 to 10, the weekly charts, the price card) | about 14 | about $0.02 | $0.04 | not a measure |
| Sprint 45's open checkpoint (the weekly look, the first-week list, Vikram's two answers) | about 5 | under $0.01 | $0.02 | not a measure |
| Sprint 46's open points, only if its report lists any | about 16 | about $0.03 | $0.05 | not a measure |
| **Sprint 47 in all** | | **about $0.04 to $0.07** | **$0.15** | the group stays under **$1** |

**The group's total:** about $0.64 after sprint 45, plus sprint 46's own line (at most $0.20, aimed at $0.10), plus sprint 47's. **Before the first call add it up from the reports; if a call would take the group past $1, stop and ask Mohit (D199).** The daily cap of $0.25 for one employee and the app's $0.50 a day stay; plan the calls over the UTC day (S47-14).

**How it stays cheap:**
- **The stand-in model for everything else:** every test and CI run, the samples' making, the whole own-post path in S47-11, and the browser checks (the stand-in where a page needs a result).
- **Short inputs:** an example is one message and at most 10 lines; the exam makes at most 2 calls an example.
- **Two tests at most** for the reply helper; below the bar it is written down and the sprint goes on.
- **Checkpoints at the start of a UTC day**, so a used-up day does not make a second try necessary.

## Changes from the outline (for decisions.md)

1. `definitions` holds the owner's designs and the history of workflows and lists; posts keep their job descriptions in `employee_specs`, forms keep their table, and built-ins stay files until the first change.
2. A run reads the version it started with; every change of a workflow, also a setting and the CEO's card, is a version.
3. "Copy a workflow" is **your own version** of the same key: settings from `may_change`, optional steps off, waits added only.
4. **Go back to version N** makes a new version with N's body, as the job card's undo.
5. Company copies of step lists, checklists and text plans; an own post pins the versions its exam ran with.
6. An own post has no tools, works when asked with a message (through the CEO), may run a writing work by a schedule from its lines, keeps its result on the task card, and its boss is chosen by code.
7. The small exam is a built-in task on the head with a fixed price of 10 credits, graded by each ability's own code; 5 of 5 and no dangerous mistake.
8. A new version of an own post starts on probation again.
9. The group's report is `plan/reports/group-6-report.md`.

## Cut first and risks (if time is short)

1. **The credit cap of an own post** (S47-08 point 5): the company's budget still holds. About 1 h.
2. **The schedule of a writing work** (S47-06 point 2): own posts work when asked only. About 1 h.
3. **`ab.fill_form`, `ab.check` and `ab.answer` in the owner's list** (S47-06 point 1): sort and write stay (the checkpoint needs only these). About 2.5 h with their example editors.
4. **Adding waits** in a workflow's own version (S47-04 point 3): settings and optional steps stay. About 1 h.
5. **The text plan editor** (S47-03 point 3): step lists and checklists stay; an own post then uses our text plans only. About 1.5 h.
6. **The phone steps of the own post form** (S47-09): all parts on one page on every width, still without sideways scroll. About 1 h.
7. **Forms in the version history** (S47-05 point 3): the order form keeps its own page. About 0.5 h.

**Never cut:** the strict check of a design; the owner's examples and the 5-of-5 bar; probation; the press before any change; runs keeping their version; "Go back" as a new version; no deleting; owner only; the live checkpoints of 44 and 45; the whole-group checks and the browser check of every page; the group report, the try list and the stop.

## Never

- Code from the owner, or from an AI, for a post or a workflow (D122); an ability that does not exist (D59); a tool given to an own post.
- A design, a version or a go-back that changes the company without the owner's press (D81); trust raised by the app (D82); an own post that skips probation.
- A message sent or posted by the app (D103); an own post's result written into the company's records.
- A real company's message, examples or lines sent to a model before the owner's yes (D68); the owner's examples in a file of the repo, in `scores.json`, in a test or a report (the repo is public).
- A row of `definitions` (or `employee_specs`, `forms`, `playbooks`) deleted; a table or column dropped; a version edited after it was saved.
- A run that changes its version in the middle; a setting changed without a version.
- A workflow version with a removed wait, an amount among its settings, a step off that is not optional, or a body that fails the file checks.
- A real model called in a test or in CI; a model name in code.
- A trade word in Python (candle, wax, wick, fragrance, kumudini; reel(s), footage, shorts, podcast(s), story/stories in `app/engine`, `app/packs/video` and `app/packs/social`); an own post's words live only in rows.
- A package whose licence is not MIT, Apache 2.0 or BSD (none is needed: the differences are code, the pages use PrimeVue).
- A push or a merge before Mohit's yes at stop E (D200); a raised cost limit (D75).
- A real person's or owner's name in the samples, the tests or the reports; made-up names only.

## Risks and open points

- **The form must be easy for a beginner** (Mohit brings a real beginner; vision point 10). Five abilities with settings is a lot; the cards say in one line what each does, the settings start filled ("Ours: a short reply"), and "Cut first" point 3 is ready if the try at stop E says it is too much.
- **Five examples are few.** 5 of 5 shows the post does the owner's own cases, not that it is right 98 % of the time. The card says "Tested with your 5 examples", the post starts on probation, and "This was wrong" keeps working (S31-07) so the owner can add a sixth example later (backlog).
- **The owner writes his own sorts and plans** in words a small model may read differently. The exam is where that shows; the result lines say which example failed and why, in code's words.
- **Pinning list versions** keeps an own post safe but means a changed text plan does nothing to it until a new version is tested. The list page says "Used by: Instagram reply helper (version 1). Make a new version of the post to use this change."
- **The places that read job files by key** may be more than the eight found; the test of S47-08 walks the job card, the job feedback, the catalog, the desk, the office and the talk with an own post, and a grep in the report lists every `get_role(`/`get_job(` with the reason it is safe.
- **Runs that started before this sprint** have no version row; they read the workflow row, which is right because no workflow was changed before the first save of this sprint.
- **Sprint 46 is being built.** This board does not depend on its details; it takes from it: one more migration (the head to build on), the Posts page and its tabs (in the group's browser check), `TextPlan.never_say` (used by the text plan editor only if it is there), `_ensure_pack` (used by `add` when it is there), its decision numbers (this board starts at D300), its cost line and any checkpoint point its report leaves open.
- **The daily limits.** The live checkpoints of 44 and 45 failed twice on the day's limits. S47-14 plans them at the start of a UTC day; if the day's $0.50 is used, the rest waits a day and the report says when.
- **Size:** about 58 hours against the outline's 45 (S47-01 to S47-12 build, about 44; S47-13 to S47-16 close the group, about 12.5). Quality first (D177); "Cut first" is ready.

## Decisions proposed (the builder confirms; numbers from D300)

- D300: Agent, sprint 47: one table `definitions` (company, kind `post`, `workflow`, `steps`, `checklist`, `text`; key, version, body, state `draft`, `probation`, `active`, `retired`; based on, change lines, exam, made by, made on) keeps the owner's designs and every version of a company's workflows and lists, never edited and never deleted. Built-in definitions stay files until a company first changes one; then the file's body is kept as version 1 and the change is version 2. Job descriptions stay in `employee_specs` and forms in `forms` (sprint 31); the history shows them together.
- D301: A workflow run uses the version it started with to its end; every change of a workflow, also a setting and the CEO's change-setting card, is a new version. A task shows the version of the post that did it, and a result names the list versions it used.
- D302: An owner changes a workflow by making **his own version of the same workflow** (never a second copy, which would start on the same events): settings within the bounds its file gives in `may_change` (no amounts), steps switched off only where the file marks them optional, and extra waits only (never one the file set removed); the version is checked like a file.
- D303: **Go back to version N** is one press, audited: it makes a new version with N's body (as the job card's undo, D125); runs started before keep theirs.
- D304: A company has its own copies of step lists, checklists and text plans, changed only within what data allows (a checklist's points checked by code cannot be changed); abilities read the company's newest version, else the file. An own post pins the list versions its exam ran with; a change reaches it only through a new tested version of the post.
- D305: An owner's own post is a form: a title, a department of the fixed list (D60), one line of what it does, 1 to 3 kinds of work from a list of measured abilities (sort, write, fill a form, check, answer) with their settings, up to 10 lines it may read, own "never" lines, an optional schedule for a writing work, an optional credit cap; no tools (D59, D122); the boss is chosen by code and the post is never a contact (D43, D157). It works when the owner asks it through the CEO with a message; its result stays on the task card; nothing is sent (D103).
- D306: An own post is offered as AI only after the owner's own examples pass: 5 to 10 examples with the right answer in each ability's shape, tested by one press with the price shown (`org.own_exam`, 10 credits), graded by each ability's own code; all right and no dangerous mistake, otherwise "for a person". The result belongs to that version. Added, it starts on probation; every new version in use starts on probation again; only the owner ends it (D82). The exam needs the AI agreement (D68), and the examples never leave the database.
- D307: `ab.write`'s grading takes optional "must say" words (`expect.must_say`); its instructions and every measured exam stay as they are.
- D308: Sprint 47 has no 20-case exam (no new ability); it may spend at most $0.15 on the live checkpoints (the reply helper's exam at most twice, and the open checkpoints of sprints 44, 45 and 46), planned at the start of a UTC day; only the call count may be raised for them, on the command line (D75). If the group would pass $1, stop and ask (D199).
- D309: The close of group 6 is `plan/reports/group-6-report.md` (the name the outline and the build prompt gave as `group-6-review.md` is changed) and the try list `plan/reports/stop-e-try.md` (at most 45 minutes); stop E waits for Mohit's yes before any push or merge (D200).
- D310: An owner may give his own post a cap of credits a month; a task of that post waits when the cap would be passed, as for an empty wallet.
- D311: Owner-only routes of this sprint answer 403 to staff and 404 to another company's owner (D282's way); an own post's desk and task cards follow the rules of every post (staff see no amounts, D109).

## For the backlog (new ideas found while writing this board; not built)

- A sixth example from "This was wrong": a wrong result of an own post becomes an example with one press, and the post is tested again.
- Own posts that work on a pack's records (an own post that reads new enquiries or late work), through receivers the owner may choose from a list.
- An own post shared between companies of one owner, or offered to other owners in the catalog after our own 20-case exam.
- A workflow made from scratch by the owner from steps that exist (only from parts, checked like a file), after own versions are used.
- Settings with amounts in an own workflow version (for example "half and half up to"), with the lower amount always counting (D82's rule for money).
- The job card's versions (`employee_specs`) in the same history component, with **Go back** there too.
- A "compare" view of two versions side by side.
- The post's exam run again by itself when a list it uses changes (with the price shown, still the owner's press).
- HR (Pooja) proposing an own post when the Researcher finds a missing role (the post recipe's row "HR (AI)"), still the owner's press.

## Mohit's end view

At stop E Mohit gets, in the chat, the three lines, the try list, the group report, the cost of the group against $1 and the question (S47-16 point 6). In the app he finds, after `flask --app wsgi db upgrade` and a restart:
- **Control → Team → Your own posts:** **Make your own post**, the four short parts, five examples, **Test with my examples** with its price, **Add as AI (on probation)**; its desk takes a message through Aditi and gives a reply to copy, with "Version 1 of your own post" on the card.
- **Control → Workflows:** every workflow in plain words, **Make your own version**, "What changes", **Save as version 2**, the history, **Go back to version 1**.
- **Control → This company → Your checklists and texts:** his own copies, each change a version.
- Everything of group 6 checked on both widths, the open live checkpoints of 44 and 45 done, and nothing pushed or merged until he says yes.
