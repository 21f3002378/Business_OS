# Sprint 36 report: Workflows v2

Built on 2026-12-21 on branch `sprint-36` (from `sprint-35`). Local commits only (D200). Guide: [docs/workflows.md](../../docs/workflows.md).

## What was built

- **S36-01, names.** "Playbook" is "workflow" in code, tests, config (`WORKFLOWS_DATA_DIR`), audit and event names (`workflow.*`). The names the
  database shows stay (`playbooks`, `playbook_runs`, `playbook_id`, the rule action `start_playbook`), because DB names never change (D180). Old
  rule rows with the key `playbook` still load.
- **S36-02, the file.** A step is one of four kinds: `work`, `job`, `wait`, `workflow`. New: `about` (old name `one_for_each` still works), `facts_from`,
  `when` conditions, `about_from`. Mistakes (unknown job, unknown workflow, a wait without `about`, a circle) are found at load time.
- **S36-03, the runner.** Parts of the machine kinds are started, ended, reminded and defaulted by code; a failed job makes the part need help; a child
  run is started in the same transaction as the part's "waiting"; a skipped part counts as done.
- **S36-04, storage.** One additive migration (`808e6e616105`): statuses `waiting` and `skipped`, columns on tasks and runs, a partial index for waits.
- **S36-05, the registry.** `app/engine/tools/jobs.py`; a pack gives `jobs`, `fact_readers`, `subject_makers`.
- **S36-06, internal orders.** `cw_enquiries.internal` (migration `206c33efd70e`). The pack registers the subject maker `internal_order`. The quote
  check refuses an internal order with a sentence; as it never gets a quote, no invoice or payment can follow. The order card shows an "Internal" chip.
- **S36-07, the office.** The live API gives each part its kind, the wait event in plain words and the times; the office shows "Machine",
  "Another team" or "Waiting until ...", and when it reminds or goes on by itself. Hindi lines added.
- **S36-08.** `quote.json` and `restock.json` name their step kind; `docs/workflows.md` is the guide.

## The design choice: who owns a job or a wait

A job, a wait or a call of another workflow has **no member** (D205). Making a "machine employee" would have put fake people in the office and the
pay lists. So `assignee_id` is empty, the kind is in `part_kind`, and the key of the job is in the task type (`job.<key>`). `playbook_runs.part_id`
has no foreign key, because it and `tasks` would point at each other and the test clean-up could not delete. D206: a child run's leader is charged like
any leader.

## Checks

- Backend: `ruff check` and `ruff format --check` clean; `pytest -n 4`: **2662 passed, 2 skipped** (one run at a time).
- Frontend: `npm run lint` clean; `npm test` 847 passed; `npm run build` ok.
- Migrations: `tests/core/test_migrations.py` goes from an empty database to the head and one step down and up; the dev database is at `206c33efd70e`.
- Browser (Edge, 1366x700 and 390x844, Flask on 5000 started and stopped by me): Clients, Control, Office open with no page error and no side scroll.
  The word list of sprint 34 (three sample clients, delivery line, chat line) does not fit: the sample studio holds only one client now, left over from
  the failed `demo-fresh` of sprint 35 (the agent-check day limit, see that report). It is not a result of this sprint. The sample could not be remade
  for the same reason, and I did not raise a limit. The chain of sprint 33 (video delivery) was therefore not walked in the browser; its tests pass.
- No new row in the errors table (4 before and after).

## Not done, honestly

- The board's test "a parent workflow asks a child through an internal order" is not a test of a real workflow: no workflow uses `internal_order` yet
  (the first one comes with the teams, sprint 45). The maker, the refusal and the board chip are tested.
- The "Internal" chip shows on the order card; it was not seen in the browser (no internal order in the sample). Only that chip appears on the order board; "the asking team's board" does not exist yet (teams come in sprint 45).
- Measuring cost of group 6 so far: $0.040 of $1. No new post in this sprint.
