# Sprint 16 report: Your team, your way

Built on branch `sprint-16` (local commits; pushed with the whole group, D130).

## Done

| Task | What | Where |
|---|---|---|
| S16-02 to S16-04 | Without the owner's yes the talk never ends in a wall: ready question, how-to and "add people" are understood by plain code; everything else says so and offers the Allow button. The question "May the AI read this company?" comes once, at the start. | `workforce/talk_plain.py`, `api/builder.py`, `AiQuestion.vue` |
| S16-05 | Posts engine: a process runs only while an AI employee holds every post it needs; it waits (paused) and resumes by itself. Adding the same post again works. | `services/posts.py`, `services/playbooks.py` |
| S16-06 | The builder lets the owner choose per post: AI employee, a person, or nobody yet. The CEO is always there. | `services/builder.py` |
| S16-07 | "Your team" in the proposal, with what waits when a post is empty. | `ProposalForm.vue` |
| S16-08 | Control, Team page and API (owner only). | `TeamView.vue`, `api/posts.py` |
| S16-09 | The talk offers "Add a Finance Manager" instead of "Prepare a quote" when the quote process waits. | `services/talk.py` |
| S16-10, S16-11 | The job card: the owner changes what an employee does and does not do; new version, undo, back to the first job. Lines set by the app cannot be removed; words about paying or approving give a warning. | `services/job_card.py`, `JobCardEditor.vue` |
| S16-12 | Ready questions fit the kind of business; three new answers, texts in English, Hindi and Hinglish. | `services/ready_answers.py`, `templates_data/` |

## Found while building

- A retired employee's name blocked adding the same post again: fixed (names of retired employees are free).

## Not done in this sprint (taken back in sprint 18, S18-11)

- The Clients page does not yet link to Team from a `post_missing` error; it shows the message.
- The "what next" line about waiting enquiries for an empty post.
- "Nobody can do this kind of work yet" does not name the post yet.
- Aditi's help names all seven ready questions instead of the company's own list (found on 2026-12-16).

## Checks

Backend `ruff`, `pytest -n 4`; frontend `lint`, `test`, `build`: see the last commit of the group.
