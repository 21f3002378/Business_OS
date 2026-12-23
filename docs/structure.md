# The map: where things are

Read this before adding a file. It is short on purpose.

## The words (one word for one thing)

| Word | Means | Where |
| --- | --- | --- |
| Post (agent) | A job in the company, done by an AI or a person | `backend/catalog/agents/` |
| Ability (skill) | A kind of work built once in code and measured once | `backend/app/engine/abilities/`; its settings in the catalog |
| Tool | A typed function a post may use; the gate decides | `backend/app/engine/tools/` |
| Job | Machine work without AI (cut, render, transcribe) | `backend/app/engine/tools/media/` (sprint 37) |
| Workflow | Who does what, in which order (was "playbook") | `backend/catalog/workflows/`, guide: `docs/workflows.md` |
| Run | One workflow working on one thing, for example one order | the database |
| Team | A department with its posts and workflows | `backend/catalog/teams/` (sprint 45) |
| Pack | Code for one area of business: client work, stock, video | `backend/app/packs/` |
| Catalog | Everything that can be added, as data | `backend/catalog/` |

## The tree

```text
backend/
  app/
    engine/            the shared engine every AI post runs on
      agent.py gate.py steps.py   the agent loop, the permission gate, the record of steps
      dispatcher.py tick.py running.py   events and schedules, the clock
      execution.py delegation.py workflows.py recipes.py   doing, handing over, workflows, recipes
      data_rule.py model_list.py  what a model may see; the list of models
      abilities/       what a post can do (fill form, sort, write, answer, check ...)
      tools/           registry.py (the tools) and receivers.py (what writes into the company); media/ (machine jobs), analysis/ (datasets and functions)
      packs.py         the contract of a pack
      gateway/         the only door to a model: routes, limits, adapters
      catalog/         paths.py (the one helper that finds the catalog), job and workflow files
    services/          business features
      accounts/        logins, profile, agreement, admin, settings, health, data export and delete
      company/         the company: templates, builder, posts, employees, people, hiring, org
      work/            tasks, approvals, drafts, job card, feedback, budgets, credits, limits
      talk/            chat, the CEO, conversations, desk, briefs, insights, notices, writing
      records/         contacts, files, finance, forms, importing, ledger, receivables, lists
    packs/             client_work/, inventory/, video/ (brief, doubts, taking, asking, cutting, rendering, reviewing, pasting) and social/ (sprint 46)
    workforce/         the code of single posts (Analyst, talk, finance, hiring, company builder)
    core/              small shared helpers; security/ holds logins and guards
    api/ cli/ models/ scenarios/ worker/
  catalog/             every definition as data (see catalog/README.md)
  evals/               exam cases and scores; evals/pictures/<role>/ holds small made-up drawings for picture exams (made by scripts/samples/make_picture_cases.py and make_shot_cases.py, never real footage)
  migrations/
  tests/               engine/ services/<area>/ packs/ api/ cli/ core/ workforce/
frontend/src/          views, layouts, components by area, api, stores (see its README.md)
scripts/checks/        the CI check scripts
scripts/samples/       makes made-up sample media (a talking sample) into a scratch folder, never into the repo
THIRD_PARTY_NOTICES.md packages and ideas we use, with their licences
docs/media-machines.md how a media machine (a worker on the `media` queue) is started
docs/structure.md      this map
plan/                  the plan, the boards, the decisions, the reports
```

Each folder with code has a `README.md` that says what is in it: `app/engine/`,
`app/services/`, `app/core/`, `backend/catalog/`, `frontend/src/`.

## Where to put a new ...

| New | Where | Also |
| --- | --- | --- |
| Post | `backend/catalog/agents/<role>.json` | its exam `backend/evals/posts/<role>.json`; follow `plan/post-recipe.md` |
| Ability | `backend/app/engine/abilities/<name>.py` | its settings in the catalog; measure it once; a test in `tests/engine/` |
| Tool | `backend/app/engine/tools/` and the registry | the gate decides who may use it |
| Job (machine work) | `backend/app/engine/tools/media/` | run on a worker queue; never calls a model. Sprint 41 added `captions_ass.py`, `clip_checks.py`, `reframe.py`, `thumbs.py`; the video pack added `clipping.py`, `clip_jobs.py`, `thumbnails.py` |
| Talks of several people (sprint 42) | `backend/app/packs/video/talks.py`, `clip_orders.py`; `backend/app/engine/tools/media/speakers.py`, `cameras.py`; `app/engine/abilities/pick_sections.py` | who speaks (from tracks, the speech engine, or one voice), chapters, show notes, cameras that follow the speaker, and the clip order that a talk asks of the shorts team. Data: `catalog/video/talks.json`, `speakers.json`, `rules/chapters.json`, `catalog/texts/show_notes.json`; workflows `video_podcast`, `video_podcast_round` |
| A video told by a narrated voice (sprint 43) | `backend/app/packs/video/narrated.py` (shots, doubts, voice job, script, edit list, labels), `voice_consents.py`, `consent_api.py`; `backend/app/engine/tools/media/voice.py`, `voice_script.py` (runs in its own Python), `voice_settings.py`; `app/engine/abilities/pick_shots.py` | the client's story becomes lines (Naina), a voice (a copy of a voice that agreed, or a standard voice) and a picture for each line. Data: `catalog/video/narrated.json`, `voice.json`, `voice_consent.json`, `delivery.json`, `rules/shots.json`, `catalog/texts/story_script.json`, `catalog/agents/story_writer.json`; workflow `video_story`; page: `ToldBlock.vue` and `VoiceConsents.vue` |
| Teams, the weekly look, HR, the Researcher, the catalog panel (sprint 45) | `backend/app/engine/catalog/team_doc.py`, `app/services/company/` (`teams.py`, `team_setup.py`, `team_health.py`, `management.py` candidates, proposals and receiver, `research.py`), `app/engine/abilities/propose.py` (`ab.propose`), `app/workforce/management.py` (leader `org.manage`), `app/api/` (`teams.py`, `management.py`, `research.py`), `app/packs/*/health.py`, `app/packs/client_work/between_teams.py`; table `management_proposals` (`app/models/management.py`, migration `5a3e91c07d2b`) | code finds the facts and candidates and works out every number; the model only picks from the list and cites facts; the owner presses, code does. Data: `catalog/teams/`, `catalog/research/`, `catalog/company/management.json`, `catalog/workflows/management.json`, `catalog/agents/{researcher,hr_manager}.json`, `catalog/texts/first_week.json`, exams `evals/posts/{ceo,general_manager,researcher,hr_manager}.json` (made by `scripts/samples/make_management_cases.py`, `make_research_cases.py`, `make_first_week_cases.py`); frontend: `components/office/{CatalogDrawer,TeamCatalogCard,PostCatalogCard,AskResearcher,BetweenTeams}.vue`, `components/results/{ProposalCard,ProposalCards,ManagementWeek}.vue`, `lib/catalogPick.js`, `api/{teams,management,research}.js`, `stores/management.js` |
| The social media team and its Posts page (sprint 46) | `backend/app/packs/social/` (`pack.py`, `models.py`, `platforms.py` the strict loader, `settings.py`, `readers.py` the material readers other packs register, `material.py` the material and the slots, `plans.py` the month's plan and **Use this plan**, `leading.py` `social.lead`, `posts.py` the states, `clips.py` the clip order to the video team, `texts.py` Nikhil's texts, `week.py` and `pack_files.py` the week's pack and **Download all**, `exports.py` numbers from exports, `datasets.py`, `health.py`, `api.py`; tables `social_plans`, `social_posts`, migration `b46d1c2a7e90`); readers in `app/packs/client_work/posts_material.py`, `app/packs/video/posts_material.py`, `app/packs/inventory/posts_material.py`; `app/engine/abilities/pick_posts.py` | what may be posted (only after **May be posted** for a client's work), the slots of the month by code, Zoya's plan by ids, the owner's press. Data: `catalog/social/` (`platforms.json`, `plan.json`, `words.json`, `exports.json`, `what_worked.json`), `catalog/texts/social_post.json`, `catalog/agents/social_manager.json`, `post_writer.json`; workflows `social_month`, `social_clips`, `social_week`, `social_stats`; exams `evals/posts/{social_manager,post_writer}.json` made by `scripts/samples/make_social_plan_cases.py`, `make_post_text_cases.py`; samples `make_social_exports.py`, `make_product_photos.py`; frontend: `views/SocialView.vue` (`/social`), `components/social/`, `api/social.js`, `stores/social.js`, `lib/social.js` |
| Your own post, versions (sprint 47) | `backend/app/models/definitions.py` (table `definitions`, migration `d47a0e3c5b18`); `app/services/company/` (`definitions.py` save, history, differences and Go back; `own_posts.py` the design, its strict check, the receiver `own.result`, add and use; `own_workflows.py` your own version of a workflow; `own_lists.py` your own step lists, checklists and text plans); `app/workforce/own_exam.py` (the small exam `org.own_exam`); `app/api/definitions.py` (lists, workflows, history, go back, `/own-posts`); changed: `app/engine/abilities/lists.py` (company lists through a registered reader), `app/engine/workflows.py` (`run_doc`, `settings_of`), `app/engine/catalog/workflow_doc.py` (`may_change`, `off`), `app/engine/catalog/workflow_files.py` (`check_workflow`), `app/engine/abilities/write.py` (`must_say` in the grade), `app/services/work/task_history.py` (`version_line`) | a company's own definitions are rows, never files; runs and tasks keep their version; Go back makes a new version; an own post is tested with the owner's examples and starts on probation. Data: `catalog/company/versions.json`, `own_lists.json`, `catalog/abilities/own_posts.json`, `catalog/texts/_own.json`, `may_change` in `catalog/workflows/quote.json` and `restock.json`; frontend: `views/OwnPostView.vue` (`/control/team/own/:key?`), `views/WorkflowsView.vue` (`/control/workflows`), `components/control/own/`, `components/versions/HistoryPanel.vue`, `components/control/{WorkflowEditor,OwnListsPanel,StepListEditor,ChecklistEditor,TextPlanEditor}.vue`, `components/results/OwnResult.vue`, `api/{ownPosts,definitions}.js`, `stores/{ownPosts,definitions}.js`; test data `backend/tests/own_posts_data.py` |
| Questions about the numbers (sprint 44) | `backend/app/engine/tools/analysis/` (`datasets.py` registry, `core_sets.py`, `functions.py` the twelve functions, `sheet_frame.py`; the only place that imports pandas, besides the pack files `datasets.py`), `app/engine/abilities/analyse.py` (`ab.analyse`), `app/services/records/analysis.py` (asking, receiver `analysis.result`, weekly charts), `sheets.py` (CSV and Excel in), `sheets_out.py` (Excel out), `app/api/analysis.py`, `app/workforce/analyst.py`, `price_check.py`; the datasets of the packs `app/packs/{client_work,inventory,video,social}/datasets.py`; tables `analysis_results`, `analysis_sheets` (`app/models/analysis.py`, migration `1758592a04ec`) | the owner asks Tara in words; the model only chooses a dataset and a function from lists and writes sentences from code's fact lines; code reads, calculates and checks every number. Data: `catalog/analysis/` (`datasets.json`, `functions.json`, `words.json`, `examples.json`, `weekly.json`, `sheets.json`, `price_check.json`), `catalog/agents/analyst.json`, exam `evals/posts/analyst.json` (made by `scripts/samples/make_analysis_cases.py`; a made-up sheet by `make_analysis_sheet.py`); page: `NumbersView.vue` (`/money/numbers`), `components/numbers/`, `components/results/PriceCheck.vue`, `api/analysis.js` |
| Video data files (shorts, captions, thumbnails) | `backend/catalog/video/` | `clips.json`, `caption_styles.json`, `safe_areas.json`, `reframe.json`, `fonts.json`, `thumbnail.json`, `colours.json`, `rules/shorts.json`, `rules/thumbnail.json`; drawn exam pictures in `backend/evals/pictures/` |
| Workflow | `backend/catalog/workflows/<key>.json` | steps and checks as data |
| Form, text, step list, checklist | `backend/catalog/forms/`, `texts/`, `steps/`, `checklists/` | read through `app/engine/catalog/paths.py` |
| Template (kind of business) | `backend/catalog/templates/` | |
| Pack (an area of business) | `backend/app/packs/<name>/` | its tests in `tests/packs/` |
| Business feature | `backend/app/services/<area>/` | the area where most of its callers are |
| A version of a company's own definition (post, workflow, list) | the table `definitions`, through `definitions.save` (`app/services/company/definitions.py`) | never edited, never deleted; Go back is a new version; the words in `catalog/company/versions.json` |
| Page | `frontend/src/views/` and a route in `router.js` | Hindi lines in `i18n/pages.hi.json` |
| Component | `frontend/src/components/<area>/` | `common/` only when three areas or more use it |
| Test | next to the code it tests: `backend/tests/<same area>/` | file names stay unique |

A path to a catalog folder is never written by hand: ask `catalog_dir("agents")` or
`catalog_file(...)`. Trade words (candle, reel, footage ...) live in data files only.

## The moves of sprint 35 (old to new)

For anyone who reads an old board.

| Old | New |
| --- | --- |
| `backend/<name>_data/` (15 folders, and `video/` since sprint 37) | `backend/catalog/<name>/`: `roles_data` is `agents`, `playbooks_data` is `workflows`, `builder_data` is `company`, `skills_data` is `people_skills`, the others keep their name without `_data` |
| `app/core/employee_spec.py`, `playbook.py` | `app/engine/catalog/employee_spec.py`, `workflow_doc.py` |
| `app/core/tools.py`, `receivers.py`, `packs.py` | `app/engine/tools/registry.py`, `tools/receivers.py`, `app/engine/packs.py` |
| `app/gateway/`, `app/abilities/` | `app/engine/gateway/`, `app/engine/abilities/` |
| `app/runtime/{agent,gate,steps,data_rule,model_list}.py` | `app/engine/` (same names) |
| `app/services/{execution,delegation,tick,running,recipes}.py` | `app/engine/` (same names) |
| `app/services/triggers.py` | `app/engine/dispatcher.py` |
| `app/services/playbooks.py`, `playbook_files.py` | `app/engine/workflows.py`, `app/engine/catalog/workflow_files.py` |
| `app/core/{auth,passwords,login_guard,register_guard,admin}.py`, `common_passwords.txt` | `app/core/security/` |
| `app/core/reading.py` | `app/workforce/reading.py` (only the workforce used it) |
| `app/services/<module>.py` | `app/services/<accounts, company, work, talk, records>/<module>.py` (the map is in `app/services/README.md`) |
| `backend/tests/test_*.py` | `backend/tests/<engine, services/<area>, packs, api, cli, core, workforce>/` |
| `frontend/src/components/*.vue` (55 loose files) | `frontend/src/components/<area>/` |
| `.github/*.py` | `scripts/checks/` |

Database tables and columns did not change. Nothing on a screen changed.
