# The talk before sprint 9

**For:** Mohit and Claude. **Time:** about 45 minutes. **Comes from:** D44 (layout), D57 (choosing the AI), D62 (sub-companies).
The pictures show sample companies, taken on 2026-12-14. Recommendations are proposals; you decide (D16). What the three
owners said belongs into this talk too, so it comes after their tests.

## 1. The layout (25 minutes)

Look at each picture and say: **keep, change, or remove?**

| Screen | Picture |
| --- | --- |
| Overview | [empty](before-sprint-9/01-overview.png), [with a request](before-sprint-9/10-request.png), [on a phone](before-sprint-9/12-phone.png) |
| Company, and a profile | [chart](before-sprint-9/02-company.png), [profile](before-sprint-9/03-profile.png) |
| Employees | [list and hiring](before-sprint-9/04-employees.png) |
| Money, Stock, Clients | [money](before-sprint-9/05-money.png), [stock](before-sprint-9/06-stock.png), [clients](before-sprint-9/07-clients.png) |
| Decisions, Rules | [decisions](before-sprint-9/08-decisions.png), [rules](before-sprint-9/09-rules.png) |
| Add a company | [first page](before-sprint-9/11-new-company.png) |

What I see, and what I would do:

| Question | What is there now | Choices | My recommendation |
| --- | --- | --- | --- |
| **A. The menu** | Seven or eight entries. On a phone it needs two rows, and the head fills a quarter of the screen | Leave it; one menu button on the phone; fewer entries | **One button on the phone, and fewer entries** (B, C) |
| **B. Company and Employees** | Two pages show the same people | Leave both; one page with the chart, the list and hiring | **One page.** The list is good on a phone, the chart on a laptop |
| **C. Decisions and Rules** | Two pages, and since sprint 8 also "What ... may do alone" in the profile | Leave; one page "Control" | **One page "Control"**, with a link to the profile |
| **D. The home screen** | Up to five boxes. Empty boxes are as large as full ones | Leave; hide what is empty | **"Needs you" large at the top.** Empty boxes become one line |
| **E. The profile** | Long: work, results, trust, job, limits | Leave; two parts, "Work" and "Job" | **Two parts** |
| **F. Talking to the CEO** | The owner opens the profile of Aditi and presses buttons (D43) | Leave; a place on the home screen with the same buttons | **A box "Ask Aditi" on the home screen** |
| **G. Hindi screens** | The app is in English, only "Listen" speaks Hindi | Leave; translate everything; translate the request card only | **Decide after the tests.** If two of three owners were stuck because of English, the request card first |

**If you agree with A to F:** about 16 hours, so a third of sprint 9. Nothing in the backend changes.

## 2. The owner chooses the AI (10 minutes)

**What we know:** the server has one setting for all companies (`MODEL_ROUTES_FILE`). Samples may use Gemini or Claude, a real
company only Claude, and only after its owner agreed (D68). Keys never appear on a screen.

| Question | Choices | My recommendation |
| --- | --- | --- |
| One choice for everything, or for each company? | All; each company | **Each company.** A sample may use the free AI, a real one may not |
| What can be chosen? | Names of models; plain words | **Plain words:** "Claude", "Gemini (free, samples only)", "No AI". One line each: where the text goes, and what it costs |
| A stronger, more expensive model? | Yes; no | **No**, until one task is measured where the cheap one is not good enough |
| When? | Sprint 9; later | **Sprint 9, only if the layout leaves room** (about 6 hours). Judges do not need it |

## 3. Sub-companies (5 minutes)

**What we know:** one company can have five lines of business, with one team and one cash box (D62). Your idea: about five
sub-companies under one main company, and one CEO above them all.

| Choice | Good | Bad |
| --- | --- | --- |
| A. As today: lines in one company | Works now. Enough for Owner O3 | One cash box for everything |
| B. A page that shows several companies side by side | About 8 hours. No CEO above, only numbers | Not your whole idea |
| C. A main company with its own CEO | Your idea | A whole sprint. Companies are closed to each other today, and that protection has to be opened carefully |

**My recommendation: A until the competition, then C.** Ask the owners: "Would you want two companies, or one with two parts?"

## 4. HR (2 minutes)

An AI employee for HR needs attendance and leave records (D59). There are none. **Recommendation: after the competition.**

## 5. What sprint 9 becomes (3 minutes)

The roadmap says: repair what the owners found, 30 or more test stories, tests against tricky texts, and the demo five times in
a row. Login, limits and backups for an open address come too (D77). With the layout (16 hours) it is full.

**My recommendation:** layout A to F and the owners' findings first, then the hardening. If it does not fit, **one more sprint**
for the hardening, before the deploy. You said earlier that sprints may be added (D44).

## Please decide

1. Layout A to G: yes or no for each.
2. Choosing the AI: in sprint 9, or later?
3. Sub-companies: A, B or C, and when?
4. One more sprint, if sprint 9 gets too full?
