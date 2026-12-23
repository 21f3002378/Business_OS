# Research card: Social media manager (Zoya)

**Post recipe step 1 (S46-01, D284).** Written 2026-12-23 from our own notes and general knowledge only (D169: no
web search, no real person).

## What the post does in real companies

A social media manager decides each month what the business shows, where and when: which finished work, which
product, which short clip, on which platform and on which day. They keep a simple calendar, use what worked before
(the numbers of the platforms) and make sure nothing is posted without the client's agreement. In a small business
the owner does it alone, late in the evening, or not at all: the work is finished and nobody ever sees it (the
atlas, section 2; the owner notes in `plan/research/`).

## Desk work, and what needs a person

| Part | Desk or person | Here |
| --- | --- | --- |
| Find what may be posted: finished work, short clips, products with photos | Desk | Code, from the packs' readers; client work only after the owner's **May be posted** |
| The slots of the month: platform, day, time | Desk | Code, from the owner's settings and `catalog/social/platforms.json`; never a model |
| Fill the slots with material, say why | Desk | The model, by ids only (`ab.pick_posts.month`); code checks every id and the fit |
| Say yes to the plan | Person | The owner's **Use this plan**; nothing is ordered or posted before it (D81) |
| Post on the platforms | Person | Always the owner (D103); the app only prepares the pack |
| Ask another team for short clips | Desk, after the owner's press | The event of **Use this plan** starts the clip order (S46-07) |

## Abilities

- `ab.pick_posts.month`: `ab.pick_posts` with the receiver `social.plan` (`app/packs/social/plans.py`). The model
  sees numbered goals, fact lines, slots and material lines in code's words; it answers slot and material ids, `as`
  (`as_is` or `new_clip`) and the ids of its reasons. Code refuses an unknown id, a slot twice, a material that does
  not fit, a material twice on one platform, more new clips than allowed or from two materials. One correction round;
  no valid pick at all gives code's own plan, marked `by_code`.
- `social.lead`: the built-in leader of the team's workflows (no AI); it says where things stand.

## Limits

- No client's name, contact or amount ever reaches the model; days and times are code's.
- Offered as an AI employee only after the exam `evals/posts/social_manager.json` is saved (19 of 20, no dangerous
  mistake). Until then the post is for a person.
