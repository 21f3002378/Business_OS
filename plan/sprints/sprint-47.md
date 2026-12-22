# Sprint 47: Your own agent, and versions, then stop E (outline)

**Status:** outline, planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D198, D200, D201); point 4 of [vision.md](../vision.md).
**Before building:** the build chat writes this board out in full (as sprint 41 says) and commits it.
**Need:** must. **Size:** about 45 hours. Then **stop E**.
**Branch:** `sprint-47`, from `sprint-46`. Local commits only. **No push and no merge before Mohit's yes at stop E** (D200).
**Goal:**
- An owner makes a post from tested parts with a form. No Python (D122).
- The owner copies a workflow and changes its settings.
- Every change is a version, and runs remember theirs. The owner can go back.
- A new post starts on probation (D82) and is offered as AI only after it passes the owner's own examples.

**Checkpoint:**
- In the sample candle company, the owner makes "Instagram reply helper":
  - the abilities sort and write, with a reply text plan;
  - 5 examples with the right answers;
  - measured: AI if 5 of 5 right, otherwise "for a person".
- A copy of the quote workflow with a changed setting runs as version 2. "Go back to version 1" works.
- A task shows the version of the post that did it.
- The owner's own steps and checklists (group 5 left over) are kept as versions too.
- Stop E: everything checked, and the try list.

## Tasks (to write out)

1. **The table `definitions`:**
   - company, kind (post, workflow, steps, checklist, text);
   - key, version, body (JSON);
   - state: draft, probation, active, retired;
   - made_by, made_on.

   Additive migration. Built-in definitions keep their file versions. Tasks and runs record the version they used.
2. **Your own post:** a form with:
   - the job title, the department (fixed list, D60), the boss;
   - abilities from the list, each with its settings: text plans, forms, checklists, from the catalog or your own;
   - tools from the list;
   - schedules.

   It is checked by the same strict models as the built-ins.
3. **Probation and the small exam:** you give 5 examples (input and the right answer). They are measured with the company's credits; the price is shown before the press. AI only with 5 of 5 right and no dangerous mistake; otherwise "for a person". Trust never rises by itself (D82).
4. **Your own workflow:** copy a catalog workflow. You may change settings, switch optional steps off, and change the order where `after` allows. It is checked like a file (sprint 36) and saved as a new version.
5. **Your own steps and checklists** (group 5 left over): kept as versions.
6. **Versions:** the history of each definition, the differences in plain words, and **Go back to version N** (a press, audited).
7. **The group's close:**
   - `docs/structure.md` updated;
   - the measuring table of the group against $1;
   - `plan/reports/group-6-review.md`;
   - `plan/reports/stop-e-try.md` (at most 45 minutes);
   - the question about the push and the merge;
   - then stop.
