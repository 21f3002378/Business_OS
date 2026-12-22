# Stop D: try list (about 45 minutes)

You try three things on your own company: short clips, a talk of two people, and a story told in a copy of your own voice. Nothing leaves the app: you send every message yourself.

## Before you start (5 minutes)

1. Stop the old backend, worker and media worker. Start them again: PostgreSQL, Redis (WSL), the backend, one worker, one beat, and the media worker (`-P solo -Q media -c 1 -n media@%h`). Run `flask --app wsgi db upgrade` once (new: the table of voice consents).
2. If your video company was made before this sprint, switch on the new workflows (`video_shorts`, `video_podcast`, `video_story` and the rounds) the way sprint 36 did, and hire Naina (Story writer) the same way. Say yes to using AI for it (D68), pictures too (D166). If you added an ElevenLabs key, the owner's yes has a new text (version 2 names voice copies); the AI agreement is version 2 as well.
3. The voice engine is already on this laptop (see the report: `VOICE_PYTHON` in `.env` must point to `%LOCALAPPDATA%\BusinessOS\voice-env\Scripts\python.exe`). Restart the media worker after you set it. The Machines page must show "Make a voice".
4. Measuring (see the sprint 43 report): Naina's script 20 of 20 and titles 20 of 20; her picture picks (`ab.pick_shots.shots`) stay at 14 of 20 after three runs, below the bar of 19. Listen and look at the pictures chosen for each line, and say if you want a stronger model for it. Ishaan's chapters (13 of 20) and notes are not yet at the bar. Cost of the group so far: about $0.50 of $1.

## Shorts (10 minutes)

1. Order short clips from one of your talks: three clips. Put the talk in (Files on the order, or `flask --app wsgi media-add`).
2. Open "The cut". Read the moments card (Riya's picks). Press Approve.
3. Check the crop around the face and the word cards on your phone.

## A talk of two people (12 minutes)

1. Order a video of a talk of two: one sound file for each person, or one mixed file.
2. Doubts, then "The cut": who speaks, the chapters card. Press Approve.
3. Watch the cameras follow the speaker; read the review view and the show notes.

## A story in a copy of your own voice (15 minutes)

1. **The consent.** In the company, open the client's card, press "Voices", record the consent sentence in the browser on this laptop (localhost; on another address the page asks for a file instead). The Hindi sentence is there too: read it aloud and tell me if it reads right. Listen to the whole recording, then press "I heard it". Only then it counts.
2. **The order.** A video of about one minute about your own company, in English, "a copy of my voice". Put in six to ten of your own pictures or clips, and a music file of your own.
3. **The script.** Open "The cut". Read the script card: change one line by hand and see its seconds change. Choose the voice (the select shows only a consent that is valid). Press Approve.
4. **The voice.** It takes about a minute for every line on this laptop (CPU). Listen to the lines (Play). Does it sound like you?
5. **The pictures.** See which picture each line shows. Check the checks. Watch the preview.
6. **The review and the end.** Client view, OK, the final file. Read the delivery notes (they name your consent and the day), the description (the narration line), and Sana's message (the reminder about YouTube's AI label).
7. **Take it back.** Press "Withdraw" on the consent, give a reason, press again. Try again on the voice step of another order: it must be refused with a sentence.

## On a strong machine (if you have one)

Make the voice environment there (`docs/media-machines.md`), set `VOICE_PYTHON`, and make the same story. Tell me how many seconds a line takes against this laptop.

## What to tell me (3 minutes)

For every step: worked, did not work, or confusing. Does the copy sound like you? Does the Hindi consent sentence read right? What felt slow? Write down what the AI picked that it should not have.
