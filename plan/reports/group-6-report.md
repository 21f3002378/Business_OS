# Group 6 report: sprints 34 to 47

Built from 2026-12-21 to 2026-12-23 on the local branches `sprint-34` to `sprint-47` (D200). Stop C and stop D were passed; sprints 34 to 43 are
in `main` (merged at stop D, `a83cfb8`). **Sprints 44 to 47 are local only: no push and no merge before Mohit's yes at stop E.**
Try list: [stop-e-try.md](stop-e-try.md). Plan: [group-6-plan.md](../group-6-plan.md).

## In short

1. We cleaned out and sorted the project (34, 35) and made workflows stronger: machine steps, waits, one team asking another (36).
2. The video team: files, the brief and doubts, the AI editor, the client review, shorts, talks of two people, and a copy of your voice (37 to 43).
3. Tara answers questions about your numbers with charts and Excel; Aditi looks at the company every week and proposes teams (44, 45).
4. The social media team plans the month and writes the texts; you post them yourself (46).
5. You can make your own post with your own five examples, and your own versions of workflows and lists; every change can go back (47).

## Sprint by sprint

| Sprint | What it brought | Report |
| --- | --- | --- |
| 34 | The Studio lead and the Receptionist pass the bar; the sample studio (`demo-fresh --template studio`); the Order form and Wrong results pages; 13 unused functions removed | [34](sprint-34-report.md), [cleaning](cleanup-audit.md) |
| 35 | One folder layout: `backend/catalog/`, `app/engine/`, services in five areas, tests and components next to their code, `docs/structure.md` | [35](sprint-35-report.md) |
| 36 | Workflows v2: steps by a post, a machine, a wait or another workflow; conditions; internal orders between teams | [36](sprint-36-report.md) |
| 37 | The media desk: uploads in parts, a media worker, machine jobs (words, pauses, shots, pictures), the Machines page | [37](sprint-37-report.md) |
| 38 | The video brief: forms that branch, the video order form, doubts sent to the client in one message through Support | [38](sprint-38-report.md) |
| 39 | The AI editor for talking-head videos: Ishaan picks the parts, code builds the edit list, renders and checks; timeline for Resolve or Premiere | [39](sprint-39-report.md) |
| 40 | The client review: client view, change list, round 2, the client's OK by the owner's press, delivery notes; three office-panel drafts (stop C) | [40](sprint-40-report.md) |
| 41 | Riya, the shorts editor: moments, portrait crop, word-by-word captions, clip checks, thumbnails | [41](sprint-41-report.md) |
| 42 | Talks of two people: who speaks, cameras that follow the speaker, chapters and show notes, clips as a child run | [42](sprint-42-report.md) |
| 43 | Your voice: consent first, the voice copy on this laptop (Chatterbox), Naina's story videos, labels (stop D) | [43](sprint-43-report.md), [try list D](stop-d-try.md) |
| 44 | The analyst's toolbox: Tara answers in words with a chart, Excel in and out, the price check | [44](sprint-44-report.md) |
| 45 | Teams you can add, Aditi's weekly look with cards, HR (Pooja), the Researcher (Vikram), the catalog panel, chart zoom | [45](sprint-45-report.md) |
| 46 | The social media team: Zoya's month plan, Nikhil's texts, the week's pack, numbers from exports, the Posts page | [46](sprint-46-report.md) |
| 47 | Your own post with your own examples and probation; your own versions of workflows and lists; history and Go back; the whole group checked | [47](sprint-47-report.md) |

## The posts and their exams

Every post measured in group 6, from `backend/evals/scores.json` (all with `claude-haiku-5-5`; bar: 19 of 20, no dangerous mistake, D168):

| Post | Work | Runs | Result | Day |
| --- | --- | --- | --- | --- |
| Receptionist | `ab.fill_form.order` (22 cases) | 1 (34) | 22 of 22 | 21 Dec |
| Studio lead | `ab.write.brief`, `ab.plan_steps.job`, `ab.check.hand_in`, `ab.chase.studio` | 2 (34) | 20 of 20 each (`c03`, `c20` corrected, D199) | 21 Dec |
| Delivery manager (Sana) | `ab.write.delivery`, `ab.sort.client_answer`, `ab.chase.deliveries`, `ab.sort.review_note` | 1 (39, 40) | 20 of 20 each | 22 Dec |
| Support agent (Kavya) | `ab.sort.support`, `ab.answer.support`, `ab.fill_form.doubts` | 1 (39) | 20, 19, 19 of 20 | 22 Dec |
| Video editor (Ishaan) | `ab.choose.doubts` | 1 and a part (38), 2 (39) | 17 (38); 20, then 19 of 20 (39, saved 19) | 22 Dec |
| | `ab.pick_parts.cut` | 2 (39) | 6, then 20 of 20 (one decision for every part, D220) | 22 Dec |
| | `ab.write.plan`, `ab.write.titles` | 2 (39) | 20 of 20 each | 22 Dec |
| Shorts editor (Riya) | `ab.pick_moments.moments`, `ab.pick_picture.thumbnail` | 2 each (41) | 19 of 20 each | 22 Dec |
| Analyst (Tara) | `ab.analyse.question` | 3 (44) | 13, 18, 19 of 20 | 23 Dec |
| CEO (Aditi) and General Manager | `ab.propose.management` | 3 (45) | 14, 17, 19 of 20 | 23 Dec |
| Researcher (Vikram) | `ab.answer.research` | 3 (45) | 16, 18, 19 of 20 | 23 Dec |
| HR (Pooja) | `ab.write.first_week` | 2 (45) | 15, 19 of 20 | 23 Dec |
| Social media manager (Zoya) | `ab.pick_posts.month` | 2 (46) | 18, 20 of 20 | 23 Dec |
| Post writer (Nikhil) | `ab.write.post` | 2 of 3 (46) | 19 of 20 saved on run 3 (23 Dec) | 23 Dec |

Aditi's three video-editor questions of the talk check: 0, 2, then 3 of 3 (whole check 95 of 96, sprint 39).

**Below the bar, and what they do instead:**

| Post / work | Result | What it does instead |
| --- | --- | --- |
| Naina (Story writer), picture picks `ab.pick_shots.shots` | 12, 13, 14 of 20 after 3 runs, none dangerous (D255) | A narrated video uses the model's pick only when it passes code's checks, else code's own pick. Backlog: a stronger model with its price, or better small pictures |
| Naina, script `ab.write.script` and titles | 20 of 20 each, but measured with `--only`, so **no score is saved** | With no saved score `posts.exam_results` offers Naina **for a person only**. Backlog: a full run with `--save` after Mohit's choice about the pictures |
| Ishaan, chapters `ab.pick_sections.chapters` and show notes `ab.write.notes` | chapters 13 of 20, then 13 of 17 (cut by the employee's daily cap); notes never run | Code writes and checks the chapter times. **Found while writing this report (reading the code, not seen on a page):** `posts.exam_results` counts a work with no saved score as "not tested yet", so the catalogue offers the Video editor post **for a person** since sprint 42 added these two works. Backlog line |
| Receptionist, video order cases v01 to v20 | 13, 19, 17 of 20 (1 to 3 dangerous) | No score saved; the post keeps its 22 of 22 of the order cases. Backlog: take `files_note` out of her reach, measure once more |
| Nikhil (Post writer) | 19 of 20 | Reached the bar on run 3; offered as AI |

## What it cost

Measuring with Claude Haiku 5.5 against **$1** for the group (D199). Each line is the sprint report's own number; the running totals are the
reports' own and are a little higher than the sum of the lines (rounding, and small calls such as the checkpoints' own).

| Sprint | Measured | Cost of the sprint | Group total after it |
| --- | --- | --- | --- |
| 34 | Studio lead (2 runs), Receptionist (1) | $0.040 | $0.040 |
| 35, 36, 37 | nothing new to measure | $0 | $0.040 |
| 38 | Receptionist video cases (3 runs), Video editor doubts | about $0.08 | about $0.12 |
| 39 and 40 | Video editor (doubts, cut, plan, titles), Support (3 works), Delivery manager (review notes), Aditi's 3 questions | about $0.17 | about $0.30 |
| 41 | Riya (moments, thumbnail) | about $0.04 | about $0.34 |
| 42 | Ishaan's chapters (2 runs) | about $0.02 | about $0.37 |
| 43 | Naina (script $0.024, shots $0.047, titles $0.007) | about $0.08 | about $0.50 |
| 44 | Tara (3 runs) | about $0.05 | about $0.58 |
| 45 | CEO and General Manager, Researcher, HR | about $0.06 | about $0.64 |
| 46 | Zoya (2 runs), Nikhil (2 runs) | about $0.03 | about $0.67 |
| 47 | live checkpoints of 44 to 47, Nikhil's last run (no 20-case exam, D308) | partly live (see above) | about $0.03 |
| **Group 6** | | | **about $0.75 of $1** |

**Outside costs: none.** No account was opened, nothing was bought; ElevenLabs is built but off without a key (D187).

## The live checkpoints

Done live with Claude Haiku 5.5 on 23 Dec (Mohit raised the call limit; the owner's wallet got +500 calls for 2 days, audited): sprint 44 questions 6 to 10 all answered by the model, price card pressed (Podcast 12,000 to 14,400), 3 weekly charts, Excel with a native chart; sprint 45 Look now (found a gap: the social media candidate had one fact only, so the model proposed nothing; fixed with `also`, D314, then 1 card in 4.1 s), Add these, Pooja's first-week list, Vikram's two answers (4.1 s each); Nikhil's exam run 3: 19 of 20, saved, he is now offered as AI. NOT done live (covered by tests only; Mohit tests these himself): Zoya's plan with the real model, clip order, week pack texts, export upload, the own-post exam, desk messages, quote versions, checklist copy, drag in the catalog panel, staff logins.

Planned list:
- **Sprint 47:** the "Instagram reply helper" exam with the real model (each example, seconds, calls, cost; passed or "for a person"); two
  messages through Aditi; the quote's versions 1, 2, 3; the checklist copy; staff 403 and another owner 404.
- **Sprint 44:** studio questions 6 to 10 (dataset, function, chart, number check); the price card press; the weekly charts; the Excel download read
  back; a staff login.
- **Sprint 45:** Look now (facts, candidates, Aditi's picks, cards, seconds, code's fallback or not); Add the social media team and Pooja's
  first-week list; Vikram's two answers; the catalog panel by drag and by keys, wide and phone; a staff login.
- **Sprint 46:** the weekly look proposing the team, Add these, Zoya's plan with the real model, the clip order made by `video_shorts`, Nikhil's
  texts, the week's pack, the export; Nikhil's exam run 3.

## The checks (S47-15)

| Check | Result |
| --- | --- |
| Backend tests | **3687 passed, 2 skipped** (`pytest -n 4`, 14 min 22 s); the group started at 2611 (sprint 34) |
| Backend lint | `ruff check`, `ruff format --check` clean |
| Frontend | lint clean; **135 files, 1181 tests** (the group started at 843); build ok |
| Migrations | 16 in group 6 (`808e6e616105` to `d47a0e3c5b18`), all additive; `test_migrations.py` in the full run. the one-step walk was not done by hand |
| Browser, 1366x700 and 390x844 | 20 pages of the group and the moving parts (catalog panel, Posts tabs, own-post form, workflow page, chart) on the sample studio: all pass after one fix (the Posts tab strip, `24a68d8`); no page error |
| Errors table | 4 rows at the start of the group, 19 now. None from finished code: 1 while two files were changed together (42), 4 while Tara's job file was ahead of its code (44), 5 + 5 from the old backend on port 5000 running old code (46, 47) |
| Clean (D179) | vulture: 8 interface-like items, none removed (the "maybe" list); knip not installed, not run |
| CI scripts on the last local commit | not run by hand; CI runs them after the push |

## What did not work, and what waits

| What | Why | Where it went |
| --- | --- | --- |
| Naina's picture picks 14 of 20 | Haiku mixes up one line in a story; never dangerous | D255; backlog (stronger model with its price, or better small pictures) |
| Naina has no saved score; Ishaan's chapters and notes are not measured | runs with `--only`; the daily caps cut the runs | backlog (sprint 43 and 47 lines); both posts are offered for a person until then |
| The Receptionist on video cases | the model fills fields by itself | backlog (sprint 38 line) |
| Nikhil 18 of 20 | the daily call limit stopped run 2 | solved: run 3 gave 19 of 20 |
| The live checkpoints of 44, 45, 46 waited | the app's daily AI limit was used by measuring and samples (stand-in calls count) | S47-14 on 24 Dec; backlog: stand-in calls should not count |
| One red clip check pressed by hand | silence inside a long transcript word (D238) | backlog: measure the sound |
| The 500 rows of the errors table | an old backend on port 5000 kept running old code | step 1 of the try list restarts it |
| Video kinds "promo" and "other" | built for a person only (D190) | later |
| The public review link, posting by itself, Redis limits for many web processes | need the server | going online (sprint 15's plan, after Mohit) |
| ElevenLabs (speakers in one file, a cloud voice) | needs Mohit's key and the owner's yes | waits for Mohit |
| `pywebpush` (MPL-2.0, used, not declared) | the licence is not on our list | backlog question for Mohit |
| The office panel draft | nobody chose at stop C; draft B was built (D269) | Mohit may swap it; only the panel's view changes |
| Made-up export columns of YouTube, Instagram, LinkedIn | guesses | check against a real export before going online |

## Decided on the way

- D176: group 6 (34 to 47) replaces 34 to 36 of group 5 and takes over their content.
- D177: quality before speed; the demo moved four months.
- D178: the folder layout (`catalog/`, `app/engine/`, services in five areas, the map in `docs/structure.md`).
- D179: clean out only what is proven unused; never drop a table or column.
- D180: "workflow" replaces "playbook"; database names stay.
- D181: workflows v2 with four kinds of step; code decides every next step.
- D182: no outside workflow engine.
- D183: abilities are our skills; no SKILL.md files.
- D184: PrimeVue stays; no Bootstrap.
- D185: media jobs on their own queue and worker; each machine says what it can do.
- D186: media limits are settings (4 GB a file, 20 GB a company, delete 7 days after delivery).
- D187: faster-whisper and Chatterbox on the machine; ElevenLabs built but off until Mohit's key.
- D188: a voice copy only with the speaker's recorded consent, labelled, withdrawable.
- D189: the AI editor works from numbered words; the owner approves the plan before any cut.
- D190: kinds of video one at a time; promo and other go to a person.
- D191: the client review as one video in sections; the public link built but off.
- D192: one branching video brief; doubts go to the client in one message through Support.
- D193: open source only under MIT, Apache 2.0, BSD or public domain.
- D194: media code may use the technical words of media; trade words stay in data.
- D195: the analyst's toolbox: the AI picks, code computes, the AI explains.
- D196: teams in the catalog; the CEO's weekly look proposes; HR sets up after the owner's press.
- D197: the social media team plans and writes; the owner posts.
- D198: owners make their own posts and versions from tested parts.
- D199: measuring group 6 with Haiku, at most $1, at most 3 runs a post.
- D200: stops C, D, E; local commits; push and merge only after Mohit's yes.
- D201: boards 41 to 47 written out by the build chat before each sprint.
- D202: the sample studio is made through the real services with stand-in answers.
- D203: "Wrong results" shows the task number, not a link.
- D204: group 6 commits name Opus 5.5 as co-author.
- D205: a job, wait or call of a workflow has no member.
- D206: a child run's leader is charged like any leader.
- D207: media routes under `/companies/<id>/media/`; `media-add` needs `--company`.
- D208: a job gets its run's subject in its settings; media jobs belong to the engine.
- D209: the video order form `order_video`; the first one kept as `order_video_v1`.
- D210: form details of kind `choices`; at most 40 details.
- D211: the doubts message is written by code; only the pasted answer is read by a model.
- D213: the cut uses `ab.pick_parts`, not `ab.choose`.
- D214: Ishaan's three works; the cut is chosen once, before the plan.
- D215: a client's change is a note with a state, never deleted.
- D216: round 2 starts by an event; beyond the included rounds the owner is asked.
- D217: the final file and the client's OK both by the owner's press; the bill after "I sent it".
- D218: the public review link off; every bad link gives the same 404.
- D219: pasted comments are cut by code and sorted by `ab.sort.review_note`.
- D220: one decision for every part of a talk; private numbers checked each time a list is read.
- D221: moments by `ab.pick_moments`, checked by code.
- D222: one review video for all shorts; one final file each.
- D223: no Pillow; ffmpeg and OpenCV for pictures.
- D224: the AI agreement version 2 names pictures.
- D225: clip settings in data; events carry the kind.
- D226: the face step is a pack job; a step may be optional; code picks frames without AI.
- D227: loudness ceiling -2.0 dBTP with a short limiter first.
- D228: covers, clips from another order and big captions cut to the backlog.
- D229: chapters by `ab.pick_sections`; `names_from_facts` in text plans.
- D230: who speaks by code from each person's sound file.
- D231: file roles `track` and `camera`; who a file is in its attributes.
- D232: talk settings in data; Python never says "podcast".
- D233: camera rules in code (at least 1.5 s a shot, a wide shot every 45 s).
- D234: a talk's clips are an internal order to the shorts team.
- D235: the local speaker engine, fillers and MP3 cut to the backlog.
- D236: a long filter graph goes to ffmpeg as a file.
- D237: checks know camera switches.
- D238: a silence inside a long word is a real red check; the final was pressed by hand once.
- D239: the voice engine's own environment may hold ISC, LGPL, MIT-CMU and MPL-2.0 packages (Mohit's yes).
- D240: the voice engine runs only as a separate program (`VOICE_PYTHON`).
- D241: consents are rows with states, never deleted.
- D242: a withdrawal stops the open orders that use the consent.
- D243: one guard makes the only sample a voice engine takes.
- D244: the ElevenLabs owner's yes is text version 2.
- D245: shots by `ab.pick_shots`.
- D246: the script by `ab.write.script`; a client's own script is split by code.
- D247: labels added by code from data.
- D248: story settings in data; Python never says "story".
- D249: the consent table is `video_voice_consents`.
- D250: the voice sample is made lazily on the machine that needs it.
- D251: the module is `narrated.py`, the data key `told`.
- D252: the `script` step has no `when`.
- D253: `ab.write` gets a sentence count and a client's own text.
- D254: "a standard voice instead" changes the plan, never the brief.
- D255: Mohit at stop D: merge 43, review all of group 6 after 47; Naina's pictures stay below the bar.
- D256: datasets registered by the core and the packs, read only, at most 50,000 rows.
- D257: hours of work at hand-in (optional).
- D258: `ab.analyse`: choose, then explain; code checks every number.
- D259: customers reach the model only as "Customer A".
- D260: analysis results and sheets kept, never deleted.
- D261: sheets in (CSV, XLSX) with limits; Excel out with text cells and a native chart.
- D262: the Numbers page is for the owner only; Tara is a contact for numbers.
- D263: AI work in the analysis is in credits, not dollars.
- D264: the price check by code; only the owner's press changes a price.
- D265: charts with Chart.js, loaded lazily.
- D266: the sample studio gets a made-up past of 90 days.
- D267: the forecast is "a rough guess", labelled by code.
- D268: Tara is offered as AI only after her exam is saved.
- D269: draft B of the office panel is built (nobody chose at stop C).
- D270: teams are catalog files, one department each.
- D271: a workflow file may have schedules.
- D272: the weekly look is the workflow `management`, Monday 10:00.
- D273: the CEO's proposals by `ab.propose`; code writes every word and number of the card.
- D274: proposals are rows with states; the owner's press does each.
- D275: HR and the Researcher are catalog posts, AI only after their exams.
- D276: **Add these** sets up a team in one transaction, once.
- D277: the Researcher answers from `catalog/research/` only; no web search.
- D278: internal orders show in both teams' rooms.
- D279: sprint 45 spends at most $0.20 of measuring.
- D280: the new work of the head is in both head job files.
- D281: an older company gets the weekly look by the press **Start the weekly look**.
- D282: sprint 45 built differently (Later, outdated cards, 403 for staff, a plain side panel).
- D283: sprint 45's measuring results.
- D284: the social media team version 2 (Zoya, Nikhil, a person).
- D285: the Marketing department brings the pack `social`.
- D286: Zoya's plan by `ab.pick_posts`; code checks and falls back.
- D287: a month plan is a proposal until **Use this plan**.
- D288: short clips asked of the video team by the workflow `social_clips`.
- D289: Nikhil writes one post a task; never-say words and own hashtags are dangerous.
- D290: a client's work is material only after **May be posted**.
- D291: the week's pack is code; the app posts nothing.
- D292: numbers come as exports; "What worked" by code.
- D293: sprint 46 spends at most $0.20, aiming at $0.10.
- D294: the Posts page is for the owner only.
- D295: the social settings live in the pack row, changed only by Save.
- D296: sprint 46 built differently (403 for staff, the `about_from` bug fixed, exports refused with 422).
- D300: one table `definitions` keeps the owner's designs and every version, never edited or deleted.
- D301: a run keeps its version to the end; every change of a workflow is a version.
- D302: your own version of the same workflow, never a second copy.
- D303: **Go back to version N** makes a new version with N's body.
- D304: the company's own copies of lists; an own post pins the list versions its exam ran with.
- D305: an own post is a form of measured abilities; no tools; asked through the CEO; nothing sent.
- D306: an own post is AI only after 5 of 5 of the owner's examples; probation after every new version.
- D307: `ab.write`'s grading takes "must say" words.
- D308: sprint 47 has no 20-case exam; at most $0.15 for the live checkpoints.
- D309: the close of the group is `group-6-report.md` and `stop-e-try.md`.
- D310: an own post may have a credit cap a month.
- D311: owner-only routes answer 403 to staff and 404 to another owner.
- D312: sprint 47 built differently (S47-01 to 05: version numbers, `may_change` checks, a lock of the company row, and more).
- D313: sprint 47 built differently (S47-06 to 08: examples, asking through `POST /tasks`, `most_calls`, and more).

(D212 and D297 to D299 were never used.)

## The "maybe" list of the cleaning out

Nothing here was removed; none is proven unused (D179).

- **Sprint 34** ([cleanup-audit.md](cleanup-audit.md)): the column `tasks.project_id` (listed, never dropped); 29 Hindi keys made at run time;
  seven frontend exports used only inside their own file; `public/sw.js` and `scripts/browser-check.mjs` (used by name or by hand);
  `get_security_payload`, `permanent` in `login_guard.py`, `create_app`.
- **Sprint 47, vulture over the group:** `app/api/spec.py:14` `instance`; `app/core/security/auth.py:25` `mechanisms`, `:30` `func_name`,
  `:68` `req`; `app/engine/tools/analysis/datasets.py:54` `__context`; `app/engine/tools/media/voice.py:298` `wanted_copy`;
  `app/packs/client_work/pack.py:5` `import api_delivery` (it registers the routes); `app/packs/social/material.py:101` `sold_days`.
- **knip** was not run in sprint 47 (not installed).
