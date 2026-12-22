# Sprint 46: The social media team (outline)

**Status:** outline, planned on 2026-12-21 (Opus 5.5, max). Agreed by Mohit (D197, D201).
**Before building:** the build chat writes this board out in full (as sprint 41 says) and commits it.
**Need:** must. **Size:** about 40 hours.
**Branch:** `sprint-46`, from `sprint-45`. Local commits only (D200).
**Goal:** the first team added through sprint 45:
- the social media team plans a month of posts from the company's finished videos and products;
- it writes the texts for each platform;
- it asks the video team for shorts;
- it makes a ready-to-post pack.

The owner posts (D103). The numbers from the platforms' exports show what worked.
**Checkpoint:**
- In the sample studio, the team is added with the management card of sprint 45. Zoya's month plan lists 8 posts on 3 platforms.
- 2 shorts are ordered from the video team as an internal order and made by `video_shorts`.
- Nikhil writes the texts within each platform's rules.
- The calendar shows them. The ready-to-post pack has the files and copy buttons. **I posted it** marks them.
- An uploaded YouTube Studio export (sample) gives "what worked" through the Analyst's tools.
- In the sample candle company, the same team plans posts with product photos.
- Zoya's `plan` and Nikhil's `write` pass 19 of 20.

## Tasks (to write out)

1. **The Social media manager:** `catalog/agents/social_manager.json`, **Zoya**, Marketing, leads the team, AI.
   - `social.plan` (`ab.choose` over the company's finished videos, shorts and products, with goals and the calendar): which, where, when.
   - Asks for shorts: a `workflow` step with an internal order to `video_shorts`.
2. **The Post writer:** `catalog/agents/post_writer.json`, **Nikhil**, Marketing, AI.
   - `social.write` (`ab.write`): caption, description, hashtags and title for each platform.
   - The rules are in `catalog/social/platforms.json`: lengths, hashtag counts, tone, what never to say.
   - No promises, prices or dates unless they are facts of the company.
3. **Workflows:**
   - `social_month` (monthly);
   - `social_week` (the week's pack);
   - `social_stats` (when an export is uploaded).
4. **The calendar and the pack:** the week's posts with the files (from the media store), the texts, copy buttons, **Download all**, and **I posted it** (D103).
5. **Numbers:** upload the CSV exports of YouTube Studio, Instagram or LinkedIn. They become datasets (sprint 44), the Analyst says what worked, and Zoya's next plan uses it.
6. **Not now:** posting by itself (the server and the platforms' approval; a decision after going online). Postiz code is AGPL, so it is not copied.
7. Exams of 20 cases each, measured. Hindi lines. Browser checks. Report.
