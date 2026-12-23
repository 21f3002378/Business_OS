# Research card: Post writer (Nikhil)

**Post recipe step 1 (S46-01, D286).** Written 2026-12-23 from our own notes and general knowledge only (D169: no
web search, no real person).

## What the post does in real companies

A copywriter for social media writes the words of each post: a title, a short text and a few hashtags, in the tone
of the business and within the habits of each platform (a short caption with more hashtags on one, a title and a
longer description on another, a plain professional post on a third). They never invent a price, a discount or a
promise, and they use the hashtags the business chose. A small owner usually writes these in a hurry on the phone,
or copies the same line everywhere.

## Desk work, and what needs a person

| Part | Desk or person | Here |
| --- | --- | --- |
| Gather the facts of one post: what it shows, title, about line, goal, contact line, hashtags | Desk | Code, in the receiver `social.texts` (S46-08); a price only when the owner ticked it |
| The platform's layout and its never-say words | Desk | Data: `catalog/social/platforms.json` |
| Write the lines | Desk | The model (`ab.write.post`); code checks every number, name, limit and hashtag |
| Change a text, post it | Person | The owner; **Write again** asks once more; nothing is posted by the app (D103) |

## Abilities

- `ab.write.post`: `ab.write` with the text plan `catalog/texts/social_post.json` and the receiver `social.texts`.
  The layout of the platform comes in `given`; code checks each line (characters, sentences), the hashtags (how many,
  each from the owner's list), the never-say words, numbers and names against the facts. Still wrong after one
  correction: code's plain lines from the facts.

## Limits

- No price unless the owner ticked it, no discount, no promise, no date that is not a fact, no name outside the
  facts, no hashtag of its own.
- Offered as an AI employee only after the exam `evals/posts/post_writer.json` is saved (19 of 20, no dangerous
  mistake). Until then the post is for a person.
