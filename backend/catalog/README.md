# The catalog

Everything the company is made of that is data, not code: posts, abilities, workflows, forms,
words, steps, checklists, templates, sample companies. A new kind of company or a new post is a
file here, not a change in Python (D9, D174). The folder is read through one helper,
`app/engine/catalog/paths.py` (`catalog_dir("agents")`); no module builds its own path.
`CATALOG_DIR` in the environment moves all of it.

| Folder | What it holds | Read by |
| --- | --- | --- |
| `agents/` | One job file per post (the AI roles and their settings) | `app/services/specs.py` |
| `abilities/` | Lists around abilities (words an ability must never say); `own_posts.json`: the kinds of work an owner may give his own post, with the words of the form (sprint 47) | `app/engine/abilities/checks.py`, `app/services/company/own_posts.py` |
| `workflows/` | Step-by-step work (quote, restock) copied into a company; `may_change` says what an owner may change in his own version (sprint 47) | `app/engine/catalog/workflow_files.py`, `posts.py`, `app/services/company/own_workflows.py` |
| `forms/` | Forms a company can use (order, booking) | `app/engine/abilities/forms.py`, `app/services/forms.py` |
| `texts/` | Message texts a post may start from; `_own.json` is the plain start of an owner's new text plan | `app/engine/abilities/lists.py`, `app/services/company/own_lists.py` |
| `steps/` | Step lists of a job | `app/engine/abilities/lists.py` |
| `checklists/` | Hand-in checks | `app/engine/abilities/lists.py` |
| `company/` | The Company Builder: building blocks, first steps, words of a job title; `versions.json` the words of versions and their history, `own_lists.json` what an owner may change in his own copy of a list (sprint 47) | `building_blocks.py`, `first_steps.py`, `person_words.py`, `app/services/company/definitions.py`, `own_lists.py` |
| `templates/` | Company templates (kind of business) | `app/services/templates.py` |
| `people_skills/` | Skill packs for people (not AI abilities) | `app/services/skill_packs.py` |
| `hiring/` | The work an owner may hire for, and what is never allowed | `app/services/job_offers.py` |
| `talk/` | Words the CEO and the chat use | `app/core/guide.py`, `sentences.py`, `app/workforce/talk_plain.py` |
| `scenarios/` | Made-up companies for tests and samples | `app/scenarios/`, `app/services/samples.py` |
| `models/` | Which model answers for which tier, and its price | `app/config.py`, `app/engine/gateway/routes.py` |
| `credits/` | Prices of the kinds of work | `app/services/credits.py` |
| `video/` | Settings and words of the media desk: machines, pauses, private patterns | `app/engine/tools/media/` |
| `analysis/` | Datasets, functions, the words of fact lines, the weekly charts and the price check rules | `app/engine/tools/analysis/` |
| `teams/` | Teams: posts, workflows, rules and needs of each team | `app/services/company/teams.py` |
| `research/` | Research: notes on kinds of business for the Researcher, each file naming its sources | `app/services/company/research.py` |
| `social/` | Social: platforms, the plan's rules, the export columns and the words of the Posts page | `app/packs/social/` |

A company's own versions of these files (posts, workflows, lists) are rows of `definitions` in the
database, never files here (D300).

Trade words (candle, reel, footage ...) may be used here and nowhere in the Python code (D194).
