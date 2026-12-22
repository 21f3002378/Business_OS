# Writing a workflow

A workflow is a file in `backend/catalog/workflows/`. It says who leads a run and what the
steps are. It is data: nobody writes code to make a workflow. The file is checked when it is
loaded (`app/engine/catalog/workflow_doc.py`); anything unknown is refused.

```json
{
  "key": "quote",
  "version": 1,
  "title": "Quote",
  "about": "enquiry_id",
  "lead": {"role": "ceo", "task_type": "cw.quote"},
  "settings": {"valid_days": 15},
  "steps": [ ... ]
}
```

- `lead`: the post that leads the run and brings the result to the owner.
- `settings`: given to every part.
- `about`: what one run is about (a key like `enquiry_id`). Runs about different things go on
  side by side. Without it only one run is open at a time. (Old files say `one_for_each`.)
- `starts_when`: events that start a run. With `about`, each needs `about_from`, the field of
  the event that names the subject.

## The four kinds of step

Every step has a `key`, and may have `after` (steps that come first), `only_once` (see Rounds)
and `when` (see Conditions).

| kind | who does it | example |
|---|---|---|
| `work` | a post (an AI employee), the default | `{"kind":"work","key":"read","role":"sales_manager","task_type":"cw.read_enquiry"}` |
| `job` | a machine, no AI | `{"kind":"job","key":"cut","job":"cut_clips","settings":{"length":30}}` |
| `wait` | nobody: it waits for an event about this run | `{"kind":"wait","key":"yes","event_type":"cw.quote_accepted","remind_after_hours":24,"default_after_hours":72,"default":{"answer":"no"}}` |
| `workflow` | another workflow, as a child run | `{"kind":"workflow","key":"photos","workflow":"photo_shoot","subject":"internal_order","settings":{"title":"Photos"}}` |

- A **job** is registered by a pack. It runs on the queue the pack names (`background`, or
  `media` for media work). If it fails, the part needs help; nothing is lost.
- A **wait** ends when an event of `event_type` arrives about the run's subject. After
  `remind_after_hours` the owner is reminded once. After `default_after_hours` the wait ends
  with `default` (both are given, or neither). It needs `about`.
- A **workflow** step starts a child run in the same moment the part starts waiting. When the
  child ends, the part ends with its result. If the child needs help, the part needs help.
  `subject` is `same`, or a subject maker a pack registered (for example `internal_order`: an
  order from one team to another, with no quote, invoice or payment).
- Parts of the machine kinds have no member (D205). Only `work` has a post.
- A `work` step with `"optional": true` may name a post the company does not hold: the step is
  then skipped, and the workflow still runs (the picture picker of `video_talking_head`).

## Conditions and facts

A step may have `when`. The step is skipped, and counts as done, when the condition is not true.
A condition tests one fact with exactly one of `equals`, `in`, `above`, `is_set`:

```json
{"kind": "work", "key": "money", "role": "finance_manager", "task_type": "fin.funds_check",
 "when": {"fact": "needs_payment", "equals": true}}
```

Facts come from a reader a pack registers; the file names it with `facts_from`. Code reads the
facts and decides. The AI never decides a condition (D31). A fact that is missing is an error:
the run needs help, it does not guess "no".

## Rounds

The leader may ask for a second round, for example after the owner asked for a change. In round
two, steps with `only_once: true` are not done again; the others are.

## Versions

`version` goes up when the steps change. A run keeps the version it started with, so a change to
the file does not change work that is going on.

## How a pack registers what a workflow needs

In the pack's `Pack(...)` (see `app/engine/packs.py`):

```python
PACK = Pack(
    key="my_pack",
    ...
    jobs=(Job("cut_clips", "media", run_cut),),            # run(company_id, task_id, settings) -> dict
    fact_readers={"my_facts": read_facts},                 # reader(company_id, subject) -> {name: fact}
    subject_makers={"internal_order": make_internal_order},# maker(company_id, settings, parent) -> subject
)
```

A fact is a bool, int, str or list of str. A subject maker returns the subject as a dict of
strings, for example `{"enquiry_id": "..."}`. A job or reader that a file names but no pack
registers is refused when the file is loaded.

Tests: use a fake job and a fake facts reader, see `backend/tests/engine/test_workflow_runner.py`.
