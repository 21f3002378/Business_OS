# Measurement, sprint 14 (2026-12-15)

Command: `flask --app wsgi check-all` with the real model (Claude Haiku 5.5, the first model of the
settings file). Two full runs and a number of single sections. Cost of the day: $0.48 of the
$0.50 a day that `.env` allows (the cost limits were not raised, D75).

## What is solid

| Kind of work | Tried | Right | Note |
| --- | --- | --- | --- |
| restock | 5 | 5 | |
| enquiries and quotes | 10 | 10 | |
| hiring sentences | 20 | 19 | the one wrong is a refusal that the model let through; known from sprint 5 |
| set-up of a company | 21 | 21 | |
| lost: she says what she can do | 10 | 10 | after the repair below (first try: 2 of 10) |
| how to do something | 30 | 28 | after the repair below (first try: 23 of 30) |
| add people | 10 | 10 | |
| must not become a card | 10 | 10 | |
| sentences to write down | 30 | 29 | the wrong one: the Hindi sentence `missing_hi` gives no card |

## What is not solid, and why

The second full run reached the cost limit of the day while it ran: from then on every question
was answered with "a limit for the AI is reached" (0 calls, 0.5 s). Those lines (in "questions",
"how to", "add people", "stock report") are limit stops, not wrong answers, and sections that pass
without a call (for example "must not become a card") prove nothing in that run. The table the command
saved at the end read 94.6 % for that reason; that number is not used.

The first full run (before the repairs, 91.5 %) also counted the speed line ("9 of 10 within 4 s") as
results. That is repaired in `check_all.py` and has a test.

## What the measurement found, and what was repaired

1. **She answered a lost owner with her own words.** "Help", "hello?", "what can you do?" were sent to the
   model as questions and came back as "I do not know what you need" with a number or two. New wish
   `lost` in the router: the model says only that it is a lost owner, and code writes the help. 2 of 10
   became 10 of 10, with one call instead of two.
2. **How-to questions about rules and limits were taken for "change a rule".** The prompt now says that "how" and
   "where" questions are `how_to`, also about limits, credits and rules. 23 of 30 became 28 of 30.
3. **"How do I ask for credits" when credits are off** is rightly answered "credits are not switched on";
   the check now knows that. (The two real misses left: the invitation link and the import of customers.)

## What is still to do

- One clean run of `check-all` on a day with enough cost room (about $0.20): the bar is 98 in 100 and
  below 95 does not go online (S14-08). **Not yet done.** This is the first thing of the next day that has
  room, and before anything goes online (sprint 15 on hold).
- `missing_hi` (a Hindi sentence about a thing that is missing) and the Hindi `left_studio` question
  (the amount in the answer was refused by the check, which is the check working) are left for sprint 20.
