# Sprint 25: Your team from a catalog, and the CEO plans a team. Report

Built on 2026-12-16 on the branch `sprint-25`, local commits.

## Done

| What | How it is now |
| --- | --- |
| Control → Team | Cards with what a post does, may use, when it works and about how many credits a month. Search, four filters |
| Try it first | The CEO does the post's work once on the records. Nobody is added, nothing is asked or saved |
| Probation | An AI employee added from the catalog starts on probation and asks before every change |
| More posts | Six posts for people (marketing, social media, support, delivery, HR, accountant) and the Analyst (AI, numbers of the week, Mondays at 9:00). The Analyst comes only when added |
| A goal to Aditi | "I want to sell online" gives a team card. Tick, press "Add these": all or nothing, and twice adds once. Without the AI's yes: a button to the catalog |
| Technology | New software firms built with the builder get the department Technology with their six posts. Existing companies do not change |
| Control room | A post can be switched off for the whole app |
| `flask check-team` | 20 goals in English, Hindi and Hinglish. **Not run with the real model**: waits for the word "measure" (about 2 cents) |

## Decided on the way (agent)

- The template "Software firm" itself is unchanged; Technology comes through the builder and through posts added later.
- The Analyst reuses the money report's sums and its fact check, and shows the key numbers of the business next to it, without amounts.
- On a team card an AI employee gets the usual name of its post.

## Checks

- Backend: ruff and the full test run. Frontend: 751 tests, lint, build. Browser: 13 pages on laptop and phone.
- AI cost: nothing. No real model was called.
