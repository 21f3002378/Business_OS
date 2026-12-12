# About the research: how it was done and how far to trust it

**Period:** 2026-12-12 to 2026-12-13. **Done by:** the coding agent (public research, transcription, reports) and
Mohit (the interviews).

## Why it was done

design-v3 §13 plans 3 to 5 owner interviews in weeks 1 and 2, and allows public operational sources as a fallback.
Three interviews were too few for a product that claims to work for any industry, so public stories were collected
as well. Both feed the same thing: workflow cards that become template rules, scenario tests and Scenario Kit
archetypes.

## What was done

| Step | What | Result |
| --- | --- | --- |
| 1. Interview guide | 30-minute structure from design-v3 §13, in a shared doc | Used for 3 interviews |
| 2. Public round 1 | 13 industries chosen with Mohit (IT services, SaaS, handmade, 3D printing, food, retail, wholesale, repair, construction, marketing agency, semiconductor, salon, clinic) | 99 cards, one report |
| 3. Public round 2 | 30 more industries, 10 parallel research passes | 166 cards, one report |
| 4. Interviews | 3 recordings, 57 minutes, mostly English with long Hindi parts | 3 anonymous cards, first assumption table |
| 5. Synthesis | Combined report, industry table, one brief per sprint | This folder |

**One card is one story.** Each records what started the work, the steps and who did them, the information and
tools, the decision points and limits, what went wrong and its cost, routines, and the owner's words. Cards cite
their source. No story was invented or merged.

## Transcription and privacy

- The recordings were transcribed on Mohit's laptop with Whisper (the `faster-whisper` library, the
  `large-v3-turbo` model). The audio was never uploaded; only the speech model was downloaded.
- The first pass garbled Hindi, so the two Hindi interviews were transcribed again as Hindi. Some Hindi lines are
  still rough, so quotes in the cards are translations of the clear parts.
- Recordings and transcripts stay in a folder outside the repository. The repository is public, so only anonymous
  cards are in it. The public research was checked for emails, usernames and phone numbers before each commit;
  none were found.

## How far to trust it

| Question | Answer |
| --- | --- |
| Does it show which problems are common? | **Yes, as a pattern.** The same problems recur across unrelated industries and sources |
| Are the counts exact? | **No.** They count industries with at least one card on a problem. A missing problem often means nobody wrote about it, not that it doesn't happen |
| Is it what Indian owners say? | **Partly.** Many Indian cards come from associations, courts, regulators or vendors, not owners. Most first-person cards in round 2 are from the UK and US |
| Can the approval rules ship as they are? | **No.** "Sourced" rules are good defaults to propose; "Inference" rules need an owner to confirm; every rupee amount must be asked |
| Does it validate the product? | **No.** Nobody outside the project has used BusinessOS. The sprint 8 usability test is the first real check |

**Known weaknesses**

- Reddit, where owners speak most freely, was blocked in round 1 and not tried in round 2.
- Several Indian and trade sites blocked automated reading; some cards rest on search summaries (about 20 in round
  2, all labelled).
- Six of the ten round-2 passes ran out of search budget before finishing.
- 16 round-1 cards and 7 round-2 cards describe events from before 2020.
- Two of the three interviews are weak evidence: one recalls work from 20 years ago, and one is the founder
  interviewing himself.
- Counts in the industry table were extracted by a script from the reports' problem tables, so any mistake there
  would carry over.

## How to use and extend it

1. On sprint planning day, read that sprint's brief in [sprint-briefs/](../sprint-briefs/README.md), then put the
   proposals you accept on the board.
2. To look up an industry, open [Industry by industry](Industry%20by%20industry.md), then follow its card numbers
   into the full report.
3. New interviews: add a card (O4, O5, ...) to [interviews/owner-interviews.md](../interviews/owner-interviews.md)
   and update the assumption table. Never commit the recording or transcript.
4. New public research: a new folder in `research_notes/` and a new report, with new card prefixes. Do not edit
   old reports' cards.

**Next research worth doing,** in order: one CA who serves many small clients; one trader or distributor; one
clinic or repair shop; then Hindi and regional-language press for shop owners, which round 2 did not reach.
