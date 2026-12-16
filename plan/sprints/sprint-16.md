# Sprint 16: Your team, your way

**Status:** built on branch `sprint-16` (2026-12-15). Report: [sprint-16-report.md](../reports/sprint-16-report.md). Mohit said yes to every recommendation (D131).
**Need:** must. **Size:** about 50 hours. **Ready by, at the latest:** Tuesday, 26 January.
**Branch:** `sprint-16`, from `plan-group-3`. Commits stay on the laptop until sprint 21 is finished and everything is tested; then all branches are pushed at once (D130).
**Goal:** a new owner starts with only the CEO and adds the posts he wants, as AI or as a person; nothing ends in "not allowed"; the owner can change each job card;
the ready questions fit the kind of business.
**Checkpoint:** Mohit's own try (D124 to D127) played again. A real IT service is made with the CEO, an AI Sales manager, a person as Finance manager and nothing else,
and "Not now" for the AI. "Hire a person in marketing" gives the people card, "What should I do next?" is answered, and a free question gets the button **Allow the AI**,
never a bare refusal. After allowing, the same question is answered. A bill says "Nobody writes bills yet: add a Finance manager"; the post is added on the Team page and
the bill works. The owner adds "Tell every colleague what to do" to Aditi's job card and takes it back with one click.

**Who asked for it:** Mohit, as a new owner on 2026-12-15 (D124 to D128), and the parts of the old sprint 16 draft that fit here (replace, change the job).
The model level and skill packs of the old draft move to [sprint 17](sprint-17.md).

## What you will see at the end

1. **Making a company:** "Your team". The CEO is always there. Every other post has three buttons: **AI employee**, **A person**, **Not now**, and under "Not now" what then
   does not happen ("Then nobody prepares quotes"). At the end one question: **"May the AI read this company?"** with **Yes, allow** and **Not now**.
2. **Without that yes Aditi still helps:** the ready questions, "add people" sentences (they become the people card), and "how do I …" questions work. Everything else gets
   one plain line and the button **Allow the AI**. Nobody meets a wall.
3. **Control → Team:** every post the business can have, who holds it (AI, a person, nobody), and **Add as AI employee**, **A person does this**, **Take away**.
4. **Work that needs a missing post** is not lost: "Nobody prepares quotes yet. Add a Sales manager", with a button to the Team page.
5. **On an employee, Job → Change:** the owner's own duties, changed words, own "do not" lines, **Undo** and **Back to the first job**. The locked lines of the app stay.
6. **Ready questions that fit the business:** a service firm sees "Open quotes" and "Money this month", not "What sells best".

The office is not changed (D128). New posts appear in their room as today.

## Questions, with my recommendation

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | **When a company is made, which posts are ticked at first?** | The posts the app proposes today are ticked **AI employee**; the owner switches each to **A person** or **Not now**. The CEO has no buttons. (Other way: nothing ticked; then a new owner without experience starts with an empty company) |
| 2 | **A post added later on the Team page: practice run or at once?** | **At once**, because it is a ready job of the app. The practice run (D48) stays for hiring with a sentence |
| 3 | **Taking away a post that a process needs** (for example the Finance manager, who checks the money of a restock) | **Allowed, with a warning** that lists what stops; its open work is cancelled, as when an employee is let go today. **Replace** = take away and add again; moving open work to the new one goes to the backlog |
| 4 | **A post needs a department the company does not have** (a Sales manager in a company without Sales) | **The department is added with its fixed name** (D60 stays: nobody renames it) |
| 5 | **What may the owner change on a job card?** | Every duty line and the one-line "what I do" (at least one duty stays, at most 15); own "do not" lines added and removed. The app's own "do not" lines and the hard limits (D63) stay locked, and the tools never change by text (D125) |
| 6 | **May the owner's sentence go to Claude before he allowed it?** | **No** (D68 stays). Without the yes, code understands ready questions, adding people and how-to questions; everything else gets the button. Another way, sending only "harmless" sentences, is not safe: a sentence can hold the names and amounts of the business |
| 7 | **The question "May the AI read this company?" at the start** | Two buttons, nothing chosen, the company cannot be made before one is pressed. Only for real companies and only when the AI service has terms (Claude); samples are not asked |
| 8 | **Which ready questions for which kind?** | Product maker: what next, what runs out, what sells best, free money. Service firm: what next, who owes me, open quotes, money this month. Every other kind: what next, free money, who owes me, money this month. Owners try them at the next meeting (parked, needs them) |

**Good to know:** a post held by a person cannot do the AI steps of a process (for example the money check of a restock, done by the Finance manager). That process then
waits, and the Team page and the proposal say so ("The restock needs the Finance manager as AI employee"). The person still gets work from the owner as today (sprint 12).

## What was checked in the code (2026-12-15)

| Finding | Where | What it means |
| --- | --- | --- |
| **The wall of D127:** `run_talk` asks `may_ask(context)` before it knows what the sentence wants; without the owner's yes every sentence ends in `say("no_ai")` | `backend/app/workforce/talk.py:197-199` | S16-02 puts code routes and the Allow button in its place |
| Other places that end in "not allowed": hiring with a sentence, reading an enquiry, a change wish of a client, an employee's step without AI | `workforce/hiring.py:136`, `packs/client_work/reading.py:85`, `packs/client_work/change.py:90`, `runtime/agent.py:99-106` (step `no_ai`), `services/task_history.py:108` | S16-04 adds the way forward to each |
| Not walls: the builder works by ticks without AI (D61), a letter in plain words without AI | `services/drafts.py:120`, `packs/client_work/drafting.py:58` | Stay |
| `agree()` only flushes, it does not commit | `services/agreement.py:43`, `_note` line 92 | It can run inside the creation of a company (S16-03) |
| The builder makes **every** post whose job fits, and Finance is a department "always" | `services/builder.py:425` (`_members`), `builder_data/company.json` | S16-06 lets the owner choose |
| `playbooks_of(template)` refuses a template where a step has no member | `services/playbook_files.py`, called in `builder.py:395` and `companies.fill_company` | S16-06 adds `need_all=False` |
| `members_by_role` finds every member with a `role_key`: people and retired ones too. `start_playbook` and `next_parts` fail with a KeyError when a post is missing; so do bills (`WHO_INVOICES = "finance_manager"`) and `install_playbook` | `services/playbooks.py:49, 142, 174, 228`; `packs/client_work/jobs.py:31, 131`; `playbook_files.py:79` | S16-05: only AI members at work, and a clear "post missing" instead of a crash |
| Letting go is refused for a post in a process ("has a part in a process"), and a test checks it | `services/employees.py:82`; `tests/test_employees.py:181-185` | S16-05 changes the rule and that test (question 3) |
| Triggers are keyed `"<role>.<rule>"`, unique for each company; a post taken away keeps its (disabled) triggers, so adding the same post again would break the unique key. `install_spec` always installs triggers | `services/triggers.py:43-58`; `services/specs.py:115, 153` | S16-05 renames old keys; S16-10 adds `keep_triggers` |
| Hiring refuses a role that is already there, and uses the job's role as `role_key` | `services/hiring.py:312, 346` | The Team page uses the same check |
| `add_person` has no `role_key`; the people card takes rows `{title, name, skills}` | `services/people.py`, `workforce/talk_people.py:33, 43` | S16-02 builds the same rows by code; S16-08 adds `role_key` |
| The template model is strict (`extra="forbid"`) | `services/templates.py:36, 98` (`CompanyTemplate`) | New template fields (`ready_questions`) need the model first |
| Ready questions are four fixed keys; Hinglish has no texts for them | `services/ready_answers.py` (`QUESTIONS`), `talk_data/sentences.json` | S16-12 |
| `AppError(message, code=, status=)` gives the JSON error `{"error": {"code", "message"}}`; the frontend reads `code` | `core/errors.py:36`, `frontend/src/api/client.js:30` | `post_missing` (409) is shown with a link |
| The office draws empty rooms small | `frontend/src/lib/office.js` | Nothing to change (D128) |
| **Tests that assume the full team:** 59 test files use the sample templates with Kabir, Rohan, Isha and Neha. Samples keep their full teams, and a builder call without `posts` makes all posts as today | `tests/conftest.py` (`make_company`), `tests/crew.py` | Only `test_talk.py:305-318` and `test_employees.py:181-185` change on purpose |

## Tasks

| ID | Area | Task | Acceptance check | Hours |
| --- | --- | --- | --- | --- |
| S16-01 | Plan | Mohit's answers in `decisions.md` | Every question has a decision | 1 |
| S16-02 | Backend | **Never a bare refusal (D127): the talk without the AI.** Code routes for ready questions, adding people and how-to; the rest gets help and the Allow offer | The table of sentences below; no model is asked (tests) | 6 |
| S16-03 | Full stack | **Allow with one press, and the question once at the start** | Agreed at creation is in the audit log; the Allow button opens the right place (tests, Vitest) | 4 |
| S16-04 | Full stack | **Every other wall gets the way forward** | Each place of the table above names where to allow it (tests) | 2 |
| S16-05 | Backend | **Posts, and an engine that does not need them** | A company with only the CEO runs; a missing post gives `post_missing`, never a crash (tests) | 7 |
| S16-06 | Backend | **Posts at the start of a company** (the builder) | CEO only, a person in a post, the old call without `posts` (tests) | 4 |
| S16-07 | Frontend | **"Your team" in the proposal** | Three buttons for each post, the CEO without (Vitest) | 3 |
| S16-08 | Full stack | **The Team page:** add, a person does this, take away | Owner only, other company 404, add twice 409, audit (tests, Vitest) | 6 |
| S16-09 | Full stack | **The CEO says "nobody does this yet"** | Offers and errors name the missing post (tests) | 3 |
| S16-10 | Backend | **The job card, changed by the owner** | New version, triggers not doubled, the next prompt has the new line, undo (tests) | 4 |
| S16-11 | Frontend | **The job card editor** | Locked lines cannot be edited (Vitest) | 3 |
| S16-12 | Full stack | **Ready questions that fit the kind of business** | Service firm without "what sells best"; every answer equal to the records (tests) | 5 |
| S16-13 | Review | Report, demo script, board, roadmap, README; the checkpoint played | All checks green | 2 |

## How to build each task

### S16-02 Never a bare refusal

1. In `run_talk` (`workforce/talk.py:197-199`) replace the `say("no_ai")` return by `return _without_ai(ask)`. Keep `quick()` first, as today.
2. New module `backend/app/workforce/talk_plain.py` with `understand(text, company, language) -> Plain | None`. **Code only, no model.** It tries, in this order:
   1. **A ready question by its words** → `("ready", key)`, only keys of the company's list (S16-12).
   2. **A how-to question:** the sentence has a how-word (`how`, `where`, `kaise`, `kahan`, `कैसे`, `कहाँ`) and `core/guide.match(text, language)` finds a topic → `("how_to", topic)`.
      Each topic in `talk_data/guide.json` gets `"words": {"en": [[...], ...], "hi": [...], "hinglish": [...]}`: groups of words that must all be in the sentence
      (`add_person`: `[["add", "person"], ["add", "people"], ["add", "staff"]]`; `raise_limit`: `[["limit"]]`; …). Every topic gets groups in the three languages.
   3. **Adding people:** a people verb (`hire`, `add`, `take on`, `recruit`, `need`, `want`, `chahiye`, `rakhna`, `jodo`, `चाहिए`, `रखना`, `जोड़ो`) and the rest splits
      (at `,`, `and`, `aur`, `और`, `&`) into 1 to 10 items where **each** item ends in a job word or a people word. Otherwise it is not a people wish ("add 5 kg flour" is not).
      The words live in `talk_data/plain_words.json`: `people_verbs`, `people_words` (person, employee, staff, member, banda, log, कर्मचारी, …), `job_words`
      (developer, tester, reviewer, designer, accountant, manager, assistant, helper, cook, driver, salesman, cashier, teacher, writer, engineer, clerk, intern, karigar,
      कारीगर, … and every post title of `builder_data/company.json`), `count_words` (one to ten, ek to das, एक to दस), `joiners`.
      Each item gives one row `{"title": …, "name": "", "skills": []}`, the same rows the model gives today (`talk_people.py:33`): the title is the job words with a capital
      ("Code reviewer"), plural made singular when the singular is a job word, and **"Team member"** when there are only people words. A count word gives that many rows
      (at most 10, `people.MOST_AT_ONCE`). "in/for <department>", "<department> mein" picks the department: when every row names the same department that the company has,
      the card starts with it (`talk_people.card_of(company_id, rows, department_id=None)`, new keyword). The answer is the people card, as `_add_people` makes it.
3. `_without_ai(ask)`: `ready` → the same code answer as the ready button (`ready_answers.answer`); `how_to` → `_how_to(ask, topic)` (`talk.py:269`, it already takes a key);
   `people` → the card; `None` → `_help(ask)` with a first line `say("no_ai_plain", language, name=<head's name>)` and the offer
   `Offer(key="allow_ai", label=say("allow_ai_label"), kind="page", to="/control/this-company#ai")`. Staff logins get `say("allow_ai_staff")` ("Only the owner can allow it")
   and no offer.
4. Sentences in `talk_data/sentences.json`, in `en`, `hi` and `hinglish`: `no_ai_plain` ("{name} may not read your company yet, so she understands only the ready questions,
   adding people and how-to questions. Press **Allow the AI** to let her help with everything."), `allow_ai_label` ("Allow the AI"), `allow_ai_staff`. **Keep `no_ai`**:
   `tests/test_failures.py:12, 66` checks it, and the task history uses it.
5. `TalkWindow.vue`: when `can_ask` is false, the input stays open (check; enable it if it is closed) and one line with the button **Allow the AI** stands above it (owner only).
6. Tests: change `tests/test_talk.py:305-318` (`test_without_the_owners_yes_no_model_reads_a_real_company`): the answer starts with `no_ai_plain`, has the offer `allow_ai`,
   and `model.asked == []`. New `tests/test_talk_plain.py` with this table, each in a real company without the yes, `model.asked == []` every time:

| Sentence | Result |
| --- | --- |
| "hire a person employee in marketing" | People card, 1 row "Team member"; department Marketing if the company has it |
| "add a tester and a code reviewer" | People card, "Tester", "Code reviewer" |
| "hire a frontend developer, a backend developer, a tester, a code reviewer, a project manager and a scrum master" | People card, 6 rows |
| "marketing mein ek banda chahiye" | People card, 1 row "Team member" |
| "hamein do helper chahiye" | People card, 2 rows "Helper" |
| "add 5 kg flour" | Help with the Allow offer (not people) |
| "how do I add a person?" | How-to `add_person` (not the card) |
| "where is my limit" | How-to `raise_limit` |
| "what should I do next" | The ready answer `what_next` |
| "Why did sales fall in March?" | Help, first line `no_ai_plain`, offer `allow_ai` |
| any sentence from a staff login | No `allow_ai` offer; the line `allow_ai_staff` |
| a sample company (the AI may read) | Unchanged: goes to the model as today |

### S16-03 Allow with one press, and the question once at the start

1. `services/builder.py` `Chosen` gets `ai_reads: bool | None = None`. In `services/drafts.create_from_draft`: for a real company, when `chosen.ai_reads is True` and
   `gateway.terms_to_agree_with()` gives terms, call `agreement.agree(company.id, terms.version, actor=actor)` after `fill_company`, in the same transaction.
   `None` or `False` = not agreed. Samples ignore it.
2. `PlanOut` (`api/schemas.py`) gets `ai_question: bool` (real company, terms exist, not agreed) and `ai_terms: {provider, version} | None`.
3. `UserMembership` (`services/companies.py`) and `MembershipOut` get `ai_reads: bool` (= `runtime/data_rule.ai_may_read(company_id)`), for the other pages (S16-04).
4. `ProposalForm.vue`: when `plan.ai_question`, a last part "May the AI read this company?" with the words of `AiAgreement.vue` (move the words into a small shared
   component `AiQuestion.vue`), two buttons, nothing chosen; **Create** is disabled until one is pressed. `lib/proposal.js` `toCreate` sends `ai_reads`.
5. `router.js` gets `scrollBehavior(to) { if (to.hash) return { el: to.hash } }`, so `/control/this-company#ai` lands on the agreement (`AiAgreement.vue` has `id="ai"`).
6. Tests: create with `ai_reads: true` → `agreement_of` agreed, one audit row; `false` and missing → not agreed; a sample → not asked. The first step "May the AI read along?"
   (`services/first_steps.py:119`, `_agreed`) is done at once after a yes. Vitest: Create disabled until a choice.

### S16-04 Every other wall gets the way forward

One sentence `allow_hint` ("You can allow it under Control, This company.") added where the AI may not read: the `NeedsHelp` texts of `workforce/hiring.py:136`
(already says it: keep), `packs/client_work/reading.py:85`, `packs/client_work/change.py:90`; the task history line of `services/task_history.py:108` gets a link to
`/control/this-company#ai` in the frontend (the component that shows a task's steps); `HireBox.vue` and the enquiry card (the `ai_reads` of `packs/client_work/api.py:118`)
show the link when the AI may not read. Tests check each text; Vitest for the two links.

### S16-05 Posts, and an engine that does not need them

1. New `backend/app/services/posts.py`:
   - `Post` (Pydantic): `key`, `title`, `department` (key), `does` (the job's `mission` from `roles_data`), `stops_without` (titles of the processes and kinds of work
     that need it), `holder` (`"ai"`, `"person"` or `None`), `member_id`, `person_only: bool = False` (used in sprint 18), `must: bool` (the head).
   - `catalogue(company) -> list[Post]`: the members of `building_blocks().members` whose `jobs_in(lines)` gives a job for the company's lines
     (`company.settings["business"]["lines"]`; when missing, as in samples and older companies, every member of the catalogue). The head first.
   - `holder_of(company_id, key)`: the member with `role_key == key` and `status != "retired"`.
   - `who_does(company, kind_of_work) -> Post | None`: the post whose job (role and `also`) lists that task type in `roles_data`.
   - `refresh_playbooks(company_id, *, actor)`: for each `Playbook` of the company, `enabled` = the lead and every step role have an AI holder at work. When it changes,
     set `Playbook.enabled`, switch the triggers that `install_playbook` made for its `starts_when` (look up their keys there), audit `playbook.paused_no_post` or
     `playbook.resumed`. Called after every change of a post and after a company is made.
2. **Engine guards:**
   - `playbooks.members_by_role` returns only `kind == "ai"` and `status != "retired"`.
   - New `PostMissingError(AppError)` in `core/errors.py`: `status = 409`, `code = "post_missing"`, the message from `posts.missing_words(company, post)`:
     "Nobody prepares quotes yet: there is no Sales manager. Add one under Control, Team."
   - `start_playbook` raises it when the playbook is disabled or the lead is missing. `next_parts` ends the run like a failed step, with the reason `post_missing`, when a
     step's post is gone (no KeyError). `install_playbook` skips a playbook whose lead is missing. `client_work/jobs.py:131`: no Finance manager → `PostMissingError`.
   - The trigger runner (`services/triggers.py`, where a trigger starts its work) catches `PostMissingError`, writes one history line and does not retry.
   - `employees.possible_steps`: `let_go` is allowed for posts in processes too, with `warning` = what stops (question 3). Change `tests/test_employees.py:181-185`.
   - `triggers.install_triggers`: when the key exists and the old trigger belongs to a retired member or is disabled, rename the old key to `"<key>~<first 8 of its id>"`
     first (history kept, unique key holds).
3. Tests (`tests/test_posts_engine.py`): a company with only the CEO answers in the talk and makes the morning brief; the quote process without a Sales manager → 409 with
   the words; with one → it runs; `members_by_role` ignores people and retired members; a post taken away and added again gives one enabled trigger and no error;
   a bill without a Finance manager → 409.

### S16-06 Posts at the start of a company

1. `Chosen` gets `posts: dict[str, Literal["ai", "person", "none"]] = {}` (a missing key means `"ai"`, so old calls and tests keep working) and
   `post_people: dict[str, str] = {}` (the person's name; empty = the post's title, as D119). The head must be `"ai"` or missing, otherwise 422 "The CEO is always there";
   an unknown key → 422.
2. `builder._members`: `"ai"` as today; `"person"` → a member `kind: "human"` with `key` = the post's key (so `role_key` is the post), no role, the person's name;
   `"none"` → not made. Departments stay as chosen.
3. `playbooks_of(template, need_all=True)`: the builder and `fill_company` pass `need_all=False`; then `posts.refresh_playbooks`.
4. `ProposedMemberOut` gets `post_key`, `must`, `stops_without`.
5. Tests (`tests/test_builder_posts.py`): CEO only → one member, the quote process disabled, the talk answers; a person as Finance manager → a human with
   `role_key = "finance_manager"`, bills say the post is missing for AI work; CEO `"none"` → 422; a call without `posts` → the same team as before.

### S16-07 "Your team" in the proposal

`components/builder/ProposalForm.vue`: the part "Your AI employees" becomes **"Your team"**: the CEO first with "Always there"; every other post one row with its title,
one line of what it does, three buttons **AI employee** / **A person** / **Not now** (start as in question 1), a name field (the AI's name or the person's name), and under
"Not now" the line from `stops_without`. `lib/proposal.js`: `startEdit` keeps `posts` and `postPeople`; `previewOf` counts AI, people and nobody; `toCreate` sends
`posts`, `post_people`, `ai_reads`. Calm, one main button (D107). Vitest: the CEO has no buttons; the payload; "Not now" shows what stops.

### S16-08 The Team page

1. New `backend/app/api/posts.py`, registered like the other blueprints, all `@company_access(role="owner")`:
   `GET /api/v1/companies/<id>/posts` → list of `PostOut`; `POST …/posts/<key>/ai` `{name?}`; `POST …/posts/<key>/person` `{name}`; `POST …/posts/<key>/remove`.
2. In `services/posts.py`: `add_ai_post` (refuse when held: 409 "already there"; add the post's department with its fixed name from `builder_data/company.json` when the
   company lacks it, question 4; member `kind="ai"`, `role_key=key`, reports to the head, spec from `specs.get_job(role, also)` and `with_limits`, `install_spec`,
   status **active**, question 2); `mark_person` (`people.add_person(..., role_key=key)`, a new keyword); `remove_post` (an AI: the steps of `employees._let_go`; a person:
   `people.let_go`). Each one: audit (`post.added`, `post.person`, `post.removed`), `emit_event`, `core/live.announce`, then `refresh_playbooks`.
3. Frontend: `frontend/src/api/posts.js` like the other API files; `views/TeamView.vue` at `/control/team`, a child route of control, and `{ name: 'team', label: 'Team' }`
   in the parts of `views/ControlView.vue`. One card for each post: who holds it, the three actions; "Take away" asks first and lists what stops.
4. Tests: staff 403, another company 404, add twice 409, a missing department is added with the fixed name, take away → process paused, add again → resumed, audit rows.
   Vitest for the page.

### S16-09 The CEO says "nobody does this yet"

- `services/talk.offers_for(head)`: "Prepare a quote" only when the quote process is enabled; otherwise the offer **"Add a Sales manager"** (`kind="page"`,
  `to="/control/team"`). The same for every process of the company that is paused for a missing post.
- `services/asking.py:54` ("has nobody who can do this kind of work yet"): add the post from `posts.who_does`: "Nobody does this yet. Add a Sales manager under Control, Team."
- `ready_answers` "what next": one line when a paused process has waiting records ("3 enquiries wait, and nobody answers them: add a Sales manager").
- The Clients page shows the 409 `post_missing` message with a link to Team (the frontend reads `error.code`).
- Tests for each.

### S16-10 The job card, changed by the owner

1. New `backend/app/services/job_card.py`:
   - `card_of(member) -> JobCard`: `mission`, `duties` (= `responsibilities`), `locked_limits` (the role file's `out_of_scope` and the company's hard limits from
     `specs.with_limits`), `own_limits` (the rest of `out_of_scope`), `may_use` (read only, as the profile shows), `changed_by_owner`, `can_undo`.
   - `change_card(company_id, member_id, *, mission, duties, own_limits, actor)`: 1 to 15 duties, each 1 to 300 characters; at most 10 own limits of at most 300;
     a new spec version from the current doc with only `mission`, `responsibilities` and `out_of_scope` (= locked + own) changed; `tools`, `task_types`, `schedules`,
     `event_subscriptions` and `limits` stay (checked). `created_by = "owner:<user id>"`. `install_spec(..., keep_triggers=True)` (new keyword; the triggers are not touched).
     Audit `employee.job_card_changed` with before and after. Lines with words of approving, paying or ordering (a list in `talk_data/plain_words.json`) give a
     **warning**, not a refusal: "Only you approve and pay. The employee will still ask you first."
   - `undo(...)`: a new version with the doc of the version before; only when the current one was made by the owner. Audit `employee.job_card_undone`.
   - `back_to_default(...)`: a new version from `get_job(role, also)` and `with_limits`.
   - Only AI members with a spec; a person has no job card (404).
2. API in `api/members.py` (owner only): `GET`/`PUT /api/v1/companies/<id>/members/<member_id>/job-card`, `POST …/job-card/undo`, `POST …/job-card/default`.
3. Tests (`tests/test_job_card.py`): new version and audit; the number of triggers is the same before and after; the next task's `system_prompt(spec)`
   (`runtime/agent.py`) has the new duty; undo and default; 16 duties → 422; no duty → 422; a locked line cannot be removed (it comes back); "you may pay the seller"
   gives a warning and no new tool; staff 403; another company 404.

### S16-11 The job card editor

`components/JobCardEditor.vue` in the "Job" part of `EmployeePanel.vue`, for the owner (others keep `JobDescription.vue`): the "what I do" line and the duties as text
fields (add, change, remove), the locked "do not" lines with a lock and "set by the app", own lines editable, **Save**, the warnings, **Undo last change**,
**Back to the first job**. Vitest.

### S16-12 Ready questions that fit the kind of business

1. `CompanyTemplate` (`services/templates.py:98`) gets `ready_questions: list[Key] = []`; the three files in `templates_data/` get the lists of question 8.
2. `fill_company` copies the list into `company.settings["ready_questions"]`. `ready_answers.questions_of(company)`: the company's list, else the template's,
   else the four of today; keys of a pack the company lacks are skipped.
3. New code answers in `services/ready_answers.py`: `running_out` (from `running_out(company)` in `packs/inventory/looks.py:125`; at most 5 goods with days left;
   none → "Nothing runs out in the next N days"), `open_quotes` (quotes with status `sent` and still valid: how many, the total as the quotes page shows it, the oldest),
   `money_this_month` (the registered insight `money_in_out` for this month). Staff logins: as the existing answers treat them (D109).
4. Texts in `talk_data/sentences.json` under `questions` for every key in `en`, `hi` and `hinglish` (Hinglish has none today). `api/talk.py` `read_talk` sends the company's
   list; `_help` (`talk.py:507`) lists the company's list.
5. `plan/research/owner-tests/ready-questions.md`: what we ask Owner 1, Owner 2 and the newcomer at the next meeting (which of the four they would press, what they would ask
   instead). No names. The meeting itself is parked (it needs them).
6. Tests: a service firm has no `best_sellers`; a product maker has `running_out`; each new answer is compared with the records; the old four still work.

## Order of building

S16-02, S16-03, S16-04 first (the fault). Then S16-05, S16-06, S16-07, S16-08, S16-09 (posts). Then S16-10, S16-11 (job card), S16-12, S16-13.
Each part ends with `ruff check . && ruff format --check . && pytest -n 4` in `backend` and `npm run lint && npm test && npm run build` in `frontend`, and a local commit.

## Builds on

`workforce/talk.py`, `workforce/talk_people.py`, `core/guide.py`, `services/agreement.py`, `services/builder.py`, `services/drafts.py`, `services/companies.py`,
`services/playbooks.py`, `services/playbook_files.py`, `services/employees.py`, `services/triggers.py`, `services/specs.py`, `services/ready_answers.py`,
`components/builder/ProposalForm.vue`, `components/EmployeePanel.vue`, `views/ControlView.vue`.

## Cut first

In this order: "Back to the first job" (S16-10, S16-11), the line in "what next" (S16-09), adding a missing department (S16-08: the post then says which department it
needs). **Never cut:** S16-02, S16-03, S16-05, S16-06, changing the job card with undo.

## Not in it

Moving open work to a new employee on replace (backlog). Changing the kinds of work or tools of an employee (never by text, D125). Posts that the owner invents
(the posts come from `builder_data/company.json`). Any change to the office (D128).
