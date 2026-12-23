# Sprint 46 report: The social media team

Built on 2026-12-23 on branch `sprint-46` (from `sprint-45`). Local commits only (D200). Mohit reviews all of group 6 after sprint 47 (D255).

## What was built

- **The team, version 2** (`catalog/teams/social_media.json`): Zoya (Social media manager, AI, leads Marketing), Nikhil (Post writer, AI) and a Social media writer (person). The Marketing department brings the new pack `social` (also when the department already exists). The CEO's rule proposes the team to studios; a second rule proposes it to sellers of products.
- **The pack `social`** (`app/packs/social/`): tables `social_plans` and `social_posts` (additive migration `b46d1c2a7e90`, states, never deleted); platforms, words and plan rules as data (`catalog/social/`); the material readers of the three packs (finished work, short clips, products with photos; a client's work only after the owner's switch **May be posted**).
- **`ab.pick_posts`** (Zoya's plan): code makes slots and material, the model fills slots and cites goals and facts, code checks every id and fit, falls back to its own plan (`by_code`). Plan the month, **Use this plan**, the plan of the 25th.
- **Short clips** (`social_clips`): one internal order a plan to the video team, made by `video_shorts` (the shared `make_clip_order`).
- **Nikhil's texts** (`ab.write.post`, plan `social_post`): `ab.write` takes layout, never-say words and a hashtag list from code; a never-say word or an own hashtag is a dangerous mistake. The price is a fact only when the owner ticks **Show the price**.
- **The week's pack** (`social_week`): files or delivery link, texts with Copy, **Download all** (zip), **I posted it**, **Not this one**, **Write again**. The app posts nothing (D103).
- **Numbers from exports** (`social_stats`): CSV or Excel of YouTube Studio, Instagram or LinkedIn through the sheets path of sprint 44; "What worked" by the Analyst's functions with no model call; Zoya reads the lines in her next plan.
- **The Posts page** `/social` (owner only; tabs: This week, Calendar, Plan, What Zoya may use, Numbers, Settings) with Hindi lines.
- **Samples:** the sample studio and the candle maker get social settings and made-up exports (`scripts/samples/make_social_exports.py`, `make_product_photos.py`); no plan is made and no model is called while a sample is made.
- **An engine bug found and fixed:** `about_from` of an event-started workflow was never used, so such a workflow could not start; fixed in the dispatcher with a test (it also fixes `video_shorts`' own event rule).
- Decisions D284 to D296.

## Measured

Claude Haiku 5.5, 20 cases each (bar 19 of 20, no dangerous mistake):

| Work | Runs | Result | What changed |
|---|---|---|---|
| Zoya, `ab.pick_posts.month` | 2 | 18, **20 of 20** (saved) | one instruction: a slot stays empty only when no material fits it by kind and shape |
| Nikhil, `ab.write.post` | 2 (of 3 allowed) | 18, then a run cut short by the daily call limit | the text plan's words: write every line of the layout, label and colon, hashtags only from the facts' tags |

**Nikhil's exam is not finished:** the control room's limit of 300 AI calls a day was used up by the runs. One run is left; it is made after the limit resets (05:30 IST on 24 Dec), before stop E. Until a score is saved, Nikhil is offered for a person only. Cost so far about $0.03 for this sprint; the group's total is about $0.67 of $1. The measuring raised only the call count on the command line (D75), not the cost limits.

## Checks

- Backend: `ruff check` and `ruff format --check` clean. Full `pytest -n 4`: 3550 passed, 2 skipped, 2 failed on the first run; both failures were tests that assumed Zoya is offered for a person only (her score is saved now): fixed, 11 of that file pass. A test with random ids in its names made the workers disagree on the list of tests: fixed with fixed ids.
- Frontend: lint clean; 124 test files, **1087 tests pass**; build ok.
- Errors table: 14 rows, **5 more than at the end of sprint 45**, all `500` on `GET .../posts` between 12:19 and 12:57 on 23 Dec: the old backend process on port 5000 still runs the old code and read the new job files of this sprint's work (as in sprint 44). The new code is not the cause; restart that backend.

## Not done yet, and why

The live checkpoint (the weekly look proposing the team, **Add these**, Zoya's plan with the real model, the clip order made by `video_shorts`, Nikhil's texts, the week's pack, the export, the browser check at 1366x700 and 390x844), and Nikhil's last exam run. The app's daily call limit was used; they are done with the checkpoints of sprints 44 and 45 on the new UTC day, before stop E.

## Things found on the way

- A client's finished work is never posted without the owner's switch; the Studio room shows "asked by Zoya (Marketing)" for the clip order.
- The made-up export columns are guesses: check them against a real export before going online.

## Cut or left (backlog)

Posting by itself (needs the server and the platforms' approval), a second plan in a month, photos for client work. See `plan/backlog.md`.
