# Outside review 1: another agent's test of the app (2026-12-16)

Another agent tested the app at the front end (two logins, all pages) and wrote bugs and a roadmap. The full text is kept by Mohit; this page is the agent's triage. **Nothing here is built yet (Mohit's wish: only write it down, start in the next chat).** Decisions D133 to D135 are proposed below.

**2026-12-16: the full plan is [group-4-plan.md](../group-4-plan.md)** (sprints 22 to 28, every point checked again in the code, D133 to D147 proposed). Where it differs from
this page, the plan counts: bug 3 must be played in the browser first; bug 5 is only the look (a second save is already refused); the Tech department gets a safe first
step, "tools you ask for" (sprint 27).

## A. Bugs: what I found when I looked at the code

| # | Report | First look | Proposed fix | Size |
| --- | --- | --- | --- | --- |
| 1 | "I would rather tick boxes" gives "write two or three sentences" | **True.** `DescribeForm.vue` checks the length also for the tick-boxes button, and `drafts.start_draft` needs 20 letters even when `by_hand` | Skip the length check when ticking boxes; the backend takes a short placeholder text for `by_hand` | S |
| 2 | Key numbers stay old after a save or undo | **True.** After a save or undo only "Written down lately" is loaded again (`WritePanel.vue`, `UnderstoodCard.vue`, `WrittenList.vue`); `overview.load()` is not called | Call `overview.load(companyId)` after save and undo (also from the Ask Aditi card) | S |
| 3 | Close (X) of a nested dialog does not close | Not yet looked at: it is the task drawer opened from the list | Reproduce with a test, fix the close handler and focus | S |
| 4 | Finance room: no reply; "Look at it" opens `/` | **Partly by design:** only the owner's `@CEO` and `@product_manager` are answered (sprint 19, D109); the Finance head does not answer in a room. The link does look wrong | Decide: should every department head answer a mention of the owner (cost, D43: the owner talks to the CEO or a top post)? Fix the deep link to open the task drawer | M |
| 5 | Re-opened Ask Aditi shows "Save / Not right" again on a saved card | Plausible: the card state is not kept on the server. Danger: a second save | The save is idempotent by `group_id` (check), and the card must show "Saved" from the server | M |
| 6 | A handed-in human task shows "This was not done"; a human is drawn beside the CEO | Not yet looked at. The chart placement follows the department chosen when the person was added | Reproduce; show the hand-in note; put a person under the boss that was chosen | M |
| 7 | Hindi only in the menu on some pages | **Known gap** (sprint 20 report: only the daily pages) | A second round of Hindi: Control, Rules, drawers, onboarding; a list of untranslated words as a test | M to L |

## B. Features: already there, partly there, new

| Wish | State today | Proposal |
| --- | --- | --- |
| Admin console | **There:** `/control-room` (admin, second step with the code of the phone): everything, owners, companies, models, problems, settings (incl. "Anyone may make their own login"), log. The tester looked at `/admin`, which does not exist | Add a link or redirect `/admin` to the control room for admins. Add a "Report a problem" inbox view if the list is not clear |
| Tokens and cost per user, day and month | **Partly there:** per owner: calls today, this month, credits, limits; per day, kind of work and model (control room). Per department and per agent is not shown. No page for the owner | **New: "Use" page for the owner:** today, month, forecast, by department and employee and level; limits already exist ($0.50 a day, $5 a month stay). Needs the run steps to carry the member (they do: `RunStep.run -> task -> member`) |
| Dynamic departments and role plugins | **Partly there:** the owner chooses which posts exist, who is AI or a person (sprint 16); the lines of business decide the posts (sprints 16, 18); skills as files (17). Department names stay fixed (D60) | **New: a catalog "What do you want to build?"** with cards per role and department (purpose, tools, mode) from JSON files, and the CEO proposing posts for a goal. Needs D60 loosened for a few more fixed names |
| CEO as org architect | **Partly there:** the builder proposes departments and posts from the owner's words; the CEO suggests "add these people" (D119) | The CEO proposes a plan (posts, reporting lines, cost) for a goal; the owner approves; nothing exists before that |
| Workspace for each agent with up and down chat | **Partly there:** employee panel, Job, Work, the chat rooms (19) | A page per employee with its tasks, its files and results, and a thread with the boss and one with the team. Check against D122 (employees are fixed steps, not free agents) |
| Tech department that builds tools for the company | **Not there.** A software team of people exists (18). An AI that writes code and mounts an app is the "real agents" proposal (`proposals/real-agents.md`), **needs Mohit's decision** | Do not build yet. Decide first: sandbox, who reviews code, what an app may touch, cost. Security risk is high |
| Event bus (stock low starts a chain) | **There in part:** events (`emit_event`), triggers and schedules, `Pack.daily` (20) | Name the chains the owner can see ("when stock is low, ...") as ready recipes; no free automation builder |
| Streaming (SSE) | **There:** live events (office, chat). Not for text of a model | Leave |
| Practice before going live for every new plugin | **There** for hiring | Extend to new recipes when they exist |
| Knowledge base (documents) | **Not there** (Ask Aditi notes only) | Upload of price lists and SOPs per company and department; the AI may read only what the owner allows (D68). Large; its own sprint |
| Roles `platform_admin`, owner, manager, member and a secret vault | **There:** admin, owner, staff by posts; keys only in server settings | Fine; plug-in keys per company only when integrations exist |

## C. Proposed decisions (Mohit says yes or changes)

- **D133:** The seven bugs go first, in a "sprint 22 stabilise", before any new module (the reviewer's own advice, and mine).
- **D134:** The owner's "Use" page, the `/admin` redirect and the Hindi second round are in sprint 22 or 23; the role catalog and the CEO as architect come after them.
- **D135:** The Tech department that builds apps waits for your decision on real agents (D116, D122). Not planned until then.

## D. Where this goes next

[`prompt-group-4.md`](../archive/prompt-group-4.md) lists this page as input. The planning chat orders the sprints; the building follows D130 (local commits, one push at the end).
