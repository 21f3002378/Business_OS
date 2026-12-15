# Sprint 17 report: Stronger AI where it matters, and skills

Built on branch `sprint-17` (from `sprint-16`; local commits, pushed with the whole group, D130).

## Done

| Task | What | Where |
|---|---|---|
| S17-02 | Model level for each employee (light, normal, strong). The models file has `levels`; no level or a file without levels = today's route. Claude Sonnet 5.5 is the model of **strong**; the model name is only in the file. | `gateway/routes.py`, `gateway/__init__.py`, `models_data/*.json`, migration `bf4eea8d2e5d` |
| S17-03 | The price follows the level: strong costs 3 times (one number in `credits_data/prices.json`). | `services/credits.py`, `services/tasks.py` |
| S17-04 | On an employee, Job: "How strong is the AI" with the price in credits before the owner chooses; owner only; the guide topic `model_for_employee` is real now. | `services/model_level.py`, `api/members.py`, `ModelLevel.vue` |
| S17-05 | Skill packs for people from files (12 packs); one click fills the skills (at most 8). Only for people. | `skills_data/`, `services/skill_packs.py`, `SkillPacks.vue` |
| S17-06 | A limit for a day on a rule: what the employee did alone today (the company's day) plus this one; above it the owner is asked. | `services/policies.py`, `RuleForm.vue` |
| S17-07 | Two employees never remind the same customer: a customer on a waiting list is left out of the next one; noting twice does nothing. | `workforce/reminders.py`, `services/receivables.py` |
| S17-09 | Every routes file is checked for model names in the code. | `tests/test_gateway.py`, `tests/test_model_levels.py` |

## Left out, and taken back

These were left out while building, although Mohit had approved them (D131). The plan of 2026-12-16 takes them back:

- **S17-08 "Tell Aditi what was wrong"** → [sprint 18](../sprints/sprint-18.md), S18-10.
- **Models in the control room** (part of S17-04) → [sprint 21](../sprints/sprint-21.md), S21-06. The choice and the price are on the employee already.
- **Tests that sprint 17 owes** → S18-11: strong booked three times once and given back once after "no"; the data rule for every route of every level (a "never cut" item);
  a price for every kind of work that costs.

## What it costs

Nothing in tests (stand-in models). In a real company strong uses Claude Sonnet 5.5: $2 / $10 per million words, 20 times Haiku 5.5. **Mohit is told again before strong is used for real.**

## Checks

See the commit of the group's last sprint.
