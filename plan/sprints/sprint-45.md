# Sprint 45: Management sets up teams (outline)

**Status:** outline, planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D170, D196, D201).
**Before building:** the build chat writes this board out in full (as sprint 41 says) and commits it. It uses **the office-panel draft Mohit chose at stop C**. If he did not choose, stop and ask.
**Need:** must. **Size:** about 45 hours.
**Branch:** `sprint-45`, from `sprint-44`. Local commits only (D200).
**Goal:** the company is one management workflow that sets up the others:
- the CEO looks at the numbers and at the health of each team every week, and proposes teams, posts and switches from the catalog;
- HR sets them up after the owner's press;
- the Researcher says what a business like this needs;
- the catalog panel and the chart in the office make it visible.

**Checkpoint:**
- The weekly management run in the sample studio gives 1 to 3 proposals, each a card with its reason in numbers. One is "Add the social media team".
- The owner's press → HR sets up the team: posts, job cards, workflows switched on, a first-week list for people.
- The Researcher answers "which teams does a video studio need?" from the library.
- In the office, dragging a team from the panel opens its card, and Add works.
- The chart shows who leads whom.
- The CEO's `propose`, HR's `team_card` and the Researcher's `answer` pass 19 of 20.

## Tasks (to write out)

1. **Teams in the catalog:** `catalog/teams/*.json`. Each team has:
   - key, title, department (D60, fixed by code);
   - posts (catalog keys, AI or person);
   - workflows (keys);
   - recipes to switch on;
   - needs (packs, machine abilities);
   - a code estimate of credits a month.

   The first teams: sales, studio (video), social media, finance, support. A loader with strict checks.
2. **The management workflow:** `catalog/workflows/management.json`, weekly, led by the CEO (Aditi):
   1. the Analyst's numbers (sprint 44);
   2. team health, computed by code: late work, failed checks, rounds, cost against budget, waits;
   3. `ceo.propose` (`ab.choose` over a list made by code of possible proposals: add team, add post, switch a workflow, change a setting);
   4. cards. The owner presses (D81). Nothing changes by itself (D82).
3. **HR (Pooja)**, People, under the CEO (group 5's sprint 35). Turns a proposal, or the Researcher's answer, into a team card (`team_plan` exists: sprint 25). After **Add these**:
   - posts with job cards;
   - workflows copied into the company and switched on;
   - recipes on;
   - a first-week list for people.
4. **The Researcher (Vikram)**, Leadership, under the CEO.
   - Answers from `catalog/research/` (about 20 kinds of business, written with the Opus helper from the atlas `plan/research/company-roles-agent-plugin-atlas.md` and public job lists).
   - No web search until Mohit says yes at a stop (D169).
5. **The catalog panel and the chart:** the draft Mohit chose (`plan/drafts/office-panel-*.html`). Drag and drop opens a card; **Add** is a press. The chart has zoom, and each box opens the post.
6. **Internal orders between teams** (sprint 36) are shown on both teams' boards, with who asked.
7. Exams of 20 cases each for `ceo.propose`, `hr.team_card` and `researcher.answer`, measured. Hindi lines. Browser checks. Report.
