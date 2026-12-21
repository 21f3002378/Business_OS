# Instructions for coding agents

1. Read `plan/README.md` first, then the current sprint board in `plan/sprints/`
   (start with `sprint-01.md` if no other sprint is in progress).
2. The approved design is `plan/design-v3.md`. Follow `plan/conventions.md` for every change.
3. Work only on tasks on the current sprint board. New ideas go to the board as
   proposals, not into code. Record any new decision in `plan/decisions.md`.
4. No hard-coded secrets, URLs, model names or industry data: use `.env`, template JSON
   files or database rows.
5. Before finishing a task: backend `ruff check . && ruff format --check . && pytest -n 4`;
   frontend `npm run lint && npm test && npm run build`.
6. Update the task's status on the sprint board in the same commit.
7. Read `docs/structure.md` before adding a file: it says where a new post, ability, tool,
   workflow, form, pack, page or test goes.
