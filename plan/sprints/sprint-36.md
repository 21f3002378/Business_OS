# Sprint 36: Workflows v2

**Status:** planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D180, D181).
**Need:** must. **Size:** about 40 hours.
**Branch:** `sprint-36`, from `sprint-35` after its report is committed. Local commits only (D200).
**Goal:** one way to describe any team's work as data. A workflow has:
- steps done by posts;
- jobs done by machines;
- waits for something to happen about this run;
- calls to another workflow.

Code decides every next step. An AI only ever sees its own small task. The word "playbook" goes; "workflow" stays.
**Checkpoint:**
- A test workflow (in the tests, with fake posts, fake jobs and fake events) runs through all four kinds of steps:
  - a step is skipped by its condition;
  - a wait ends when an event about **its own** run arrives, and not when an event about another run arrives;
  - a wait with a default ends by itself after its time;
  - a workflow step starts a child run and goes on when the child ends.
- Each run records its version.
- Round 2 repeats only the steps that are not `only_once`.
- The quote and restock workflows run as before: all their tests green, and the browser check of sprint 33's chain passes.
- The office shows a run's steps with their state.
- No "playbook" is left in code or on screens; database names stay.

## What Mohit will see at the end

1. On screens: "Workflow" where it said "process" or "playbook". In the office, a run shows its steps:
   - who or what does each: a post, "machine", or "waiting for the client";
   - its state: waiting, working, done, skipped, needs help.
2. Nothing else changes yet. Sprints 37 to 40 use this for the video team.

## What was checked in the code (2026-12-21; paths before sprint 35, see `docs/structure.md` for the new ones)

| Finding | Where | Task |
| --- | --- | --- |
| The leader's task is the parent; the steps are its parts (child tasks), handed out by delegation; the parent waits as `waiting_children` and runs again when its last part is done | `app/services/playbooks.py` (`next_parts`), `app/services/delegation.py` (`hand_out`), `app/services/tasks.py` (`after_done`) | S36-03 |
| A step is a task of an **AI** member only (`members_by_role` filters `kind == "ai"`) | `app/services/playbooks.py:278-286` | S36-03 |
| Each company has its own copy of a workflow in the table of `Playbook` (`definition` JSON, `enabled`); `PlaybookRun` has `because` and `data_origin`; the leader's task carries `playbook_run_id` | `app/models/work.py`; `app/services/playbook_files.py` (copy into a new company) | S36-01, S36-04 |
| One run per thing: `one_for_each` with `about`; the open run is found by `Task.input.contains(subject)` | `playbooks.py:133-192`, `:265-275` | S36-02 |
| An event cannot say what a run is about (validator) | `app/core/playbook.py` (`check_steps`: "an event cannot say what the run is about") | S36-02 |
| Rounds: steps with `only_once` are not handed out again when `context.round > 1` | `playbooks.py:225` | S36-03 |
| The owner's OK already exists for a post's work (policies, approvals; the task waits for the owner's press) | `app/services/policies.py`, `approvals.py`, `execution.py` (`_ask_owner`) | S36-03 (a `wait` step is **not** needed for your OK) |
| Workflows start from events through the dispatcher (`starts_when`, `filter`, `once_per`) | `app/services/triggers.py` (`_react`, `_fire`) | S36-02 |

## The design (decided; the Opus helper checks it against the code before building)

**Job, wait and workflow steps are tasks of the run too.** So delegation, `after`, rounds, `after_done`, "needs help", "try again" and the office work for them as they do today. The difference is who finishes them:

| Kind | The part task | Who finishes it |
| --- | --- | --- |
| `work` | As today: a task for the post's AI member | The AI; your OK first if the post's rule says "ask first" (policies) |
| `job` | Type `job.<key>`, no model call, sent to the job's queue | The worker that runs the registered job; its result goes into the task |
| `wait` | Status "waiting", with the event type and the run's subject | The dispatcher, when a matching event about the same subject arrives; the tick, for the reminder and the default |
| `workflow` | Starts a child run and waits | The child run's leader task, when it is finished |

**Who owns a job or wait task.** Two choices:
- a member of a new kind, one per company, called "machine". The office knows members, but every place that lists members must then skip it;
- no member at all: `member_id` may be empty for these two kinds. Queries that join members must then allow it.

The Opus helper reads `tasks.py`, `delegation.py` and the office code, chooses, and writes the reason in `plan/decisions.md` ("Agent, sprint 36"). **Recommendation: no member**, if fewer than about 10 queries need changing.

**The engine never imports a pack.** It knows:
- jobs, from `register_job`;
- readers of facts, from `register_facts`;
- makers of subjects for child runs, from `register_subject_maker`.

The packs register them, as they register receivers today.

## Tasks

### S36-01 One word: workflow (P0, 5 h) — done 2026-12-21

1. Rename in code:
   - `PlaybookDoc` → `WorkflowDoc`;
   - `Playbook` → `Workflow`, `PlaybookRun` → `WorkflowRun`, with `__tablename__` unchanged;
   - `Task.playbook_run_id` → `workflow_run_id`, with `mapped_column("playbook_run_id", ...)`;
   - `start_playbook` → `start_workflow`;
   - `playbook_led_by` → `workflow_led_by`;
   - audit and event names: keep the old ones and add the new ones, because old rows exist;
   - the API routes, renamed with the frontend in the same commit;
   - texts and i18n, with Hindi lines (D148).
2. **No database renames, no migration for names.** Old JSON (field `one_for_each`) must still load from the companies' rows. Add a test that loads a company copy written before this sprint.
3. All checks green; one commit.

### S36-02 The workflow file v2 (P0, 6 h) — done 2026-12-21

`app/engine/catalog/workflow_doc.py`. The checks stay strict: anything unknown is refused when loaded.

1. `about`: the old `one_for_each`, accepted under both names.
2. `facts_from`: the key of a registered reader of facts. It returns a dict of simple values: bool, int, str, or a list of str.
3. Each step gets `kind`: `work` (the default, so old files load), `job`, `wait` or `workflow`. The fields of each kind:

   | Kind | Fields |
   | --- | --- |
   | `work` | `role`, `task_type` (as today) |
   | `job` | `job` (a registered key), `settings` (dict) |
   | `wait` | `event_type`; `remind_after_hours` (optional); `default_after_hours` with `default` (a dict for the result), optional, both or neither |
   | `workflow` | `workflow` (key), `subject`: `"same"`, or the key of a registered subject maker such as `"internal_order"` |

4. Each step may have `when`: `{fact, equals | in | above | is_set}`. Conditions read only facts. A fact that does not exist is an error at run time, not a silent "no".
5. `starts_when[].about_from`: the field of the event's payload that names the subject. The old validator ("an event cannot say what the run is about") is allowed when `about_from` is set.
6. Checks when loaded, besides today's (unique keys, known `after`, no circle, no step giving work back to the leader):
   - a `job` key is registered;
   - a `wait` has an event type;
   - a `workflow` step does not call its own workflow, directly or through another.
7. Tests: one valid file of each kind; one invalid file for each check.

### S36-03 The runner (P0, 10 h, Opus helper) — done 2026-12-21

`app/engine/workflows.py`:
1. **`next_parts`** builds parts of every kind. A step whose `when` is false becomes a part already "skipped". `after` treats skipped as done. `only_once` works as today.
2. **Job parts:**
   - On creation the task is sent to the job's queue (`job.queue`) as one Celery task with the task id. Media jobs go to the `media` queue (sprint 37); a fake job runs in the tests.
   - When the job finishes: the result goes into the task; done, then `after_done`.
   - When it fails: "needs help" with the reason in plain words, and the leader's card shows it. "Try again" sends it again.
3. **Wait parts:**
   - The dispatcher looks at each new event. A waiting part whose `event_type` matches and whose subject matches the run's subject is finished with the event's payload as its result.
   - The tick sends a reminder once after `remind_after_hours`: a card for the owner, or for the post that chases (a setting).
   - After `default_after_hours`, the part is finished with `default` plus `{"defaulted": true}`, and an event `workflow.defaulted` is written.
4. **Workflow parts:** `start_workflow` of the child, with:
   - the same subject; or
   - a subject from the registered maker, for example a new internal order (S36-06).

   The part waits. When the child's leader task finishes, the part is done with the child's result; when the child fails, the part needs help.
5. **Who does an AI step.** `members_by_role` stays as it is for `work` parts. The other kinds need no member (see the design).
6. Every run stores the `version` of its workflow (migration, below).
7. Tests, one for each:
   - each kind of part;
   - a wait with the wrong subject does not end;
   - the reminder comes once;
   - the default and `workflow.defaulted`;
   - a skipped step lets the next ones go on;
   - a child run's result reaches the parent;
   - round 2;
   - two events at the same moment end a wait only once (locks, as in `start_playbook`).

### S36-04 Storage (P0, 3 h) — done 2026-12-21 (migration 808e6e616105)

Additive migration:
- `version` (int, not null, default 1) on the runs table;
- on tasks, whatever the chosen design needs:
  - the kind of a part;
  - `waits_for` (event type and subject), with an index for the dispatcher;
  - `remind_on`, `default_on`;
  - `job_key`.

Migrations from an empty database, then one step down and up.

### S36-05 The registry of jobs (P0, 3 h) — done 2026-12-21

`app/engine/tools/jobs.py`:
- `register_job(key, *, queue, run, needs=())`. `run(company_id, task) -> dict` does the work. `needs` lists machine abilities (used from sprint 37).
- `register_facts(key, reader)` and `register_subject_maker(key, maker)`.
- The gate: a job runs only for a company that has the job's pack switched on. The company always comes from the task, never from a model (as with tools today).
- A fake job and a fake facts reader for the tests.

### S36-06 Internal orders (P1, 4 h) — done 2026-12-21

1. In `client_work`, an order may be **internal**: one team asks another, and the client is the company itself. Additive migration: `internal` (bool, default false), and nullable client fields if needed.
2. An internal order never gets a quote, an invoice or a payment; those services refuse it with a sentence.
3. It shows on the order board with an "Internal" chip, and on the asking team's board.
4. The pack registers the subject maker `internal_order`: a new internal order with a title, the asking run, and the settings of the step.
5. Tests:
   - a parent workflow asks a child workflow for work through an internal order;
   - the quote service refuses an internal order;
   - both boards show it.

Built: the quote check refuses it (`internal_order`); an internal order never has a quote, so no invoice or payment can follow. The test that a parent run asks a child through the maker waits for S36-08 (the real workflow); here the maker and the board are tested.

### S36-07 The office shows a run (P1, 4 h) — done 2026-12-21

1. Where the office or the task page shows a run, each part shows:
   - its kind: icon of the post, a machine, or an hourglass for "waiting for …", with the event in plain words from data;
   - its state;
   - for a wait, when it reminds or uses the default.
2. Plain words for events go into `catalog/talk/event_words.json`, which exists.
3. Hindi lines; a Vitest test.

Built: the live API gives each part `kind`, `wait_event` (plain words from `event_words.json`, through `event_words()` in `engine/recipes.py`), `remind_on`, `default_on`. The office shows "Machine", "Another team" or "Waiting until …", with the time of the reminder. `waiting` and `skipped` are known states. The browser check is part of S36-09.
4. The browser check at 1366x700 and 390x844 with the test workflow, made by a test helper command.

### S36-08 Quote and restock in v2, and the guide (P1, 2 h) — done 2026-12-21

1. Write `catalog/workflows/quote.json` and `restock.json` in the v2 form (`about`). All their tests stay green.
2. Write `docs/workflows.md`, the guide for whoever writes a workflow:
   - the four kinds, each with an example;
   - conditions and facts;
   - rounds;
   - versions;
   - how a pack registers jobs, facts and subject makers.

### S36-09 Checks and report (P0, 2 h) — done 2026-12-21

- The checks as in S34-12, and the browser check of sprint 33's chain.
- `plan/reports/sprint-36-report.md`, with the design choice of who owns a job or wait task.
- Update the board, roadmap, backlog and README.
