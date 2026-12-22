# Group 6: one engine for many teams, and the video team (sprints 34 to 47)

**For:** Mohit. **Written:** 2026-12-21 with Opus 5.5 (max), after group 5 was merged into `main` (merge commit `4c00786`).
**Your answers (2026-12-21):**
- Build both voice engines now.
- Talking-head videos first.
- Organise the folders "in your way", and clean out junk code.
- Spend up to $1 on measuring, including the two posts below the bar.

The date of the demo moved four months, so **quality comes before speed** (D177).
**How to build it:** paste [prompt-group-6-build.md](prompt-group-6-build.md) into a new chat with Sonnet 5.5 at medium effort.
**Research behind it:** [research/video-agents-and-data.md](research/video-agents-and-data.md) (open source, licences, voice models, analyst data).

## In short

1. **Clean and organised first (34, 35).**
   - Code and files that nothing uses go out, and so do the dependencies nobody uses.
   - Every definition (posts, workflows, forms, texts, checklists) moves into one folder, `backend/catalog/`.
   - The engine that all AI posts share moves into one folder, `backend/app/engine/`.
   - A map says where everything is.
2. **One way to describe any team's work (36).**
   - A workflow is a file. It has steps done by posts, jobs done by machines, waits for you or the client, and calls to another team's workflow.
   - Code decides every next step.
   - An AI never sees a workflow, only its own small task, so more workflows never confuse it.
3. **The video team, one kind of video at a time, each perfect before the next (37 to 43).**
   - The media desk turns files into data: words with times, pauses, shots, pictures. It works on this laptop or on a stronger machine.
   - A brief asks only what changes the edit. Doubts go to the client through Support.
   - The AI editor cuts talking-head videos from their words, and the client reviews section by section.
   - Then come shorts, podcasts, and story videos narrated in a copy of the speaker's own voice.
4. **Data for the people who manage (44).** The Analyst chooses from pandas tools we test once, and gets charts and Excel in and out.
5. **Management sets up teams (45), the social media team (46), your own agent (47).**
   - The CEO proposes teams from the catalog, and you press.
   - The social media team is the first team added that way. It asks the video team for shorts.
   - Owners make their own posts from tested parts, with versions.

**Three stops:**
- **C** after sprint 40: you edit your own talking-head video from start to end, and you choose a draft of the office panel.
- **D** after sprint 43: all kinds of video, and the voice copy.
- **E** after sprint 47: everything.

At each stop the branches are pushed and merged only after your yes (D200).

## What I learned from your video project

Your project in `C:\vscoding\videoediting_company_agentic_workflow` has 9 departments and about 6,700 lines (Flask and SQLite). I read it without changing anything.

| What it does well | Where it goes here |
| --- | --- |
| An intake form with kind, length, shape, the role of each clip, voice, a reference video and what the client likes | The video brief (38), shorter and branching by kind |
| Filmstrips (four pictures) for the AI to look at | The pictures of the media desk (37) |
| Finding silence, removing retakes, cropping the Zoom toolbar | Pauses and repeats in the phrase list (37). The screen crop comes with classes, later |
| A delivery folder with the video, subtitles, the timeline, style rules and a check file | Delivery notes and files (40) |
| Client review with comments at a time | The client review (40) |

| Problem | Why it hurts | Here |
| --- | --- | --- |
| One rulebook ("creator grid", 16:9 talks) for every video | Shorts, podcasts and talks need different cuts | A workflow and rules for each kind (D190) |
| The AI gives itself a score ("9.66/10 PASS") | Nobody checks the checker | Code checks, plus exams with right answers (D168) |
| The voice copy was left out because the laptop is weak | A strong machine could do it | Each machine says what it can do. A step it cannot do waits and says why (D185) |
| Real footage went to the free Gemini key | Free keys may be used for training | Real footage goes only to Claude, and only after the owner's yes (D68, D166) |
| Prices in the code | The owner cannot change them | Prices stay the owner's, as today |
| One run from the start to the end | No place for your OK or the client's | Steps that wait (D181) |
| edge-tts for the AI voice | It uses a Microsoft service unofficially | Chatterbox's own voice (MIT licence) |

## How the company works, from the top

```text
You (owner) ── talk to ──> the CEO (Aditi)
                              │  management workflow, every week: numbers → health of each team → proposals → your press
                              ▼
             Teams, from the catalog: Sales · Studio (video) · Social media · Finance · Support · ...
                              │  each team runs its workflows
                              ▼
             Workflows: steps done by posts (AI or person) · jobs done by machines · waits (you, the client) · other workflows
                              │  each step is one small task
                              ▼
             Posts: a job file = a few abilities with their settings + the tools it may use + an exam
                              │
                              ▼
             Abilities (code, measured once): fill a form · sort · write · answer · plan steps · check · chase · choose parts · analyse
             Tools (code, behind the permission gate): records · media jobs · analysis functions
```

This is the "universal agent" from ChatGPT's answer: one shared engine and many definitions.
- The engine is the dispatcher, the agent loop, the workflow runner, the permission gate and the record of steps.
- Posts are definitions, not separate programs (D174).
- BusinessOS has most of this already. Group 6 makes it visible and adds what is missing: workflows v2, jobs on machines, and versions.

**One word for one thing:**

| Word | Means | Where |
| --- | --- | --- |
| Post (agent) | A job in the company, done by an AI or a person | `catalog/agents/` |
| Ability (skill) | A kind of work built once in code and measured once | `app/engine/abilities/`; its settings in `catalog/` |
| Tool | A typed function a post may use; the gate decides | `app/engine/tools/` |
| Job | Machine work without AI (cut, render, transcribe), run on a worker | `app/engine/tools/media/`, registered by key |
| Workflow | Who does what, in which order (was called "playbook", D180) | `catalog/workflows/` |
| Run | One workflow working on one thing, for example one order | the database |
| Team | A department with its posts and workflows | `catalog/teams/` (sprint 45) |
| Pack | Code for one area of business: client work, stock, video | `app/packs/` |
| Catalog | Everything that can be added, as data | `backend/catalog/` |

## The new folder layout (D178)

You asked for an organised project, not ChatGPT's exact tree. This is my layout:

```text
backend/
  app/
    engine/          the shared engine every AI post runs on
      agent.py gate.py steps.py execution.py delegation.py dispatcher.py workflows.py tick.py running.py recipes.py ...
      abilities/     fill_form, sort, write, answer, plan_steps, check, chase (+ choose, analyse)
      tools/         the tool registry, receivers, jobs (+ media/ in 37, analysis/ in 44)
      gateway/       the models: Claude, Gemini, LM Studio, fake; limits and costs
      catalog/       one helper for the catalog folders, the strict file checks, versions (47)
    services/        business features, grouped: accounts/ company/ work/ talk/ records/
    packs/           client_work/ inventory/ (+ video/ in 38)
    workforce/       older code of single posts (Analyst, talk, finance, hiring, company builder)
    core/            small shared helpers (money, words, dates, writing, fact check) and security/
    api/ cli/ models/ scenarios/ worker/
  catalog/           every definition as data (the 15 *_data folders today)
    agents/ abilities/ workflows/ forms/ texts/ steps/ checklists/ company/ templates/
    people_skills/ hiring/ talk/ scenarios/ models/ credits/ (+ video/ teams/ analysis/)
  evals/             exam cases and scores (unchanged)
  migrations/  tests/ (the same folders as app/)
frontend/src/        components grouped by area
scripts/checks/      the CI check scripts (in .github/ today)
docs/structure.md    the map: every folder in one line, and the words above
```

- Nothing changes on the screens. An agent that builds finds a thing by its name.
- A move changes no behaviour. There is one area per commit, with all checks green. `git mv` keeps the history.
- Database names never change.

## Cleaning out (D179)

What nothing uses goes out. Tools find the candidates:
- `vulture` for Python;
- `knip` for the frontend;
- `deptry` for unused dependencies;
- a search for data files that no loader reads.

A search by name and the tests prove each one. The report lists every removal and the line counts before and after.

**Never removed:**
- what a test, a page, a command, a data file or a migration uses;
- database tables and columns (only listed, for a later decision);
- the plan's history. Finished prompts and old drafts only move to `plan/archive/`.

If the chat is unsure about something, it stays and goes on the "maybe" list.

## Workflows v2 (D180, D181)

A workflow file has four kinds of steps:

| Kind | Who does it | Example |
| --- | --- | --- |
| `work` | A post, AI or person (as today) | The Video editor chooses what to keep |
| `job` | A machine, no AI | Transcribe, render, check loudness |
| `wait` | Nobody: it waits for something to happen about this run, with a reminder and, if set, a default after a time | Your OK of the plan; the client's review; the answers to doubts |
| `workflow` | Another workflow, maybe of another team | The podcast workflow starts the shorts workflow for its clips |

A step can have a condition on the run's facts. For example, "only if the brief wants shorts" skips the step otherwise.

Rounds of changes work as today: a step marked `only_once` is not done again in round 2. A run is started in one of three ways:
- by a press;
- by an event about one thing (for example "quote accepted" for order 12);
- by another workflow.

Each run records the version of the workflow it used.

**Why the AI is never confused by many workflows:** the AI never reads a workflow, and it never chooses the next step; code does both. Each step gives one post one small task with only what that task needs. Adding the tenth workflow changes nothing for the first nine.

**Not used:** LangGraph, CrewAI, the OpenAI Agents SDK and Google ADK (D182). We took their good ideas: definitions as data, a graph of steps that can pause for a person, handoffs, guardrails and evaluation. Our runner already keeps its state in Postgres, with approvals and the office view. A second engine would keep the same state twice and weaken D81 and D122.

## The video team

### Posts

| Post | AI or person | What it does | Sprint |
| --- | --- | --- | --- |
| Receptionist (Meera) | as measured | Fills the brief from the client's message, choosing the kind of video from a list | 31, 38 |
| Studio lead (Dev) | as measured | Leads the studio's workflows; plans; checks a person's hand-in | 32 |
| **Video editor (Ishaan)**, new | AI | Doubts, the plan, the cut, titles; chapters and show notes for podcasts | 38, 39, 42 |
| **Shorts editor (Riya)**, new | AI | Moments for shorts, hooks, thumbnail picks | 41 |
| **Story writer (Naina)**, new | AI | The narration script, and the shots for each line | 43 |
| Support (Kavya) | AI | Sends the doubts, sorts the client's answers | 33, 38 |
| Delivery manager (Sana) | AI | The delivery message, rounds of changes | 33, 40 |
| Media desk | code, not a post | Reads, cuts and renders files on the machines | 37 |
| Editor (person) | person | Finishes in DaVinci Resolve or Premiere when the owner wants | 32 |

The "File preparer" of the group 5 plan becomes the media desk (code) plus the Video editor (D176).

### Kinds of video and their workflows (D190)

| Kind | Example | Workflow | Sprint |
| --- | --- | --- | --- |
| `talking_head` | YouTube talk, class, explainer, 5 to 30 minutes | prepare → doubts → plan (your OK) → cut → render → check → titles → client review → final | 39, 40 |
| `shorts` | 15 to 60 seconds, vertical | moments → 9:16 crop → big captions → hook → check → review | 41 |
| `podcast` | 2 to 4 people, 30 to 120 minutes | who speaks → clean pauses → chapters → notes → clips (calls `shorts`) → review | 42 |
| `story` | narration over footage | script (your OK) → voice copy → shots for each line → music → review | 43 |
| `promo`, `other` | ads, weddings, films | a person edits, as today | later |

A feature film is out of reach: it needs a team of people and months. Code picks the workflow from the kind in the brief; an order of a kind without a workflow goes to a person editor.

### The video brief (D192)

The form asks only what changes the edit. The app reads by itself:
- the length and format of each file;
- the sound level;
- a guess of the language and of the number of speakers.

**Every kind** (at most 12 questions):

1. What kind of video? → picks the workflow.
2. Where will it be posted (YouTube, Instagram, YouTube Shorts, LinkedIn, WhatsApp, website)? → shape, longest length, loudness.
3. How long should it be? Choices by kind, or "as short as it stays good" → the target length.
4. Your files: upload them, and say what each one is: the main talk, extra shots, music, a logo, your own voice-over.
5. Voice: one of these four.
   - Only your voice as it is.
   - A narration in a copy of your voice. This needs your recorded OK.
   - A standard AI voice.
   - You send a recorded voice-over.
6. Captions: none, simple subtitles, or big word-by-word captions. In which language: as spoken, English or Hindi?
7. A video you like (link), and what you like in it: the pace, captions, music, colours, zooms, the start, or something else (one line). The app does not download it; your words become choices from lists.
8. Must keep, must cut: a part that must stay, or must go (a mistake, a name, a private detail)?
9. Music: none, or you send it. We do not take music from the internet, because of licences.
10. By when do you need it?
11. Your look: logo and colours (optional).
12. Do you also need a title and description, a thumbnail, or chapters?

**Only for its kind:**
- **Talking-head:**
  - remove mistakes and repeated takes (yes by default);
  - the pace: tight, normal or relaxed;
  - zoom on cuts: none or some;
  - a name line at the start.
- **Shorts:**
  - how many (1, 3, 5 or 10);
  - from which video: an upload or an earlier order;
  - your own moments (times), or we choose;
  - a hook line on screen.
- **Podcast:**
  - how many people speak, and their names;
  - video or sound only;
  - one sound track per person?;
  - show notes;
  - how many short clips.
- **Story:**
  - the story in 3 to 5 lines, or your script;
  - who narrates: a copy of your voice, a standard AI voice, or you record it;
  - photos and footage you own the rights to;
  - the mood of the music.

**Doubts after the files arrive.** Code finds the plain ones:
- the footage is shorter than the wanted length;
- there is no main talk;
- the music is shorter than the video;
- the files have different shapes;
- the sound is very quiet;
- two files have the same words;
- there is a phone number or an address;
- some words were unclear.

The Video editor reads the phrases and adds the ones only a reader finds:
- two takes of the intro;
- a part off the topic;
- a wish in the brief that the footage cannot meet.

Every doubt has choices and a default. Kavya writes one short message with all of them; you send it (D103). The client's answer, pasted, fills the brief. If the client does not answer in time, the defaults are used and the client is told which.

### The media desk and the machines (D185, D186)

- Media work runs on its own queue and worker. Long renders never block the AI posts. That worker can run on a stronger machine that shares the database, Redis and the files.
- Every machine says what it can do: cut and render, words (small or large model), shots, pictures, 9:16 crop, voice copy, speakers. The Machines page shows each machine with the reason and the fix: "install the voice model", "add a key", "a machine with an NVIDIA card makes this ten times faster".
- A step that no machine can do waits and says so. It is never skipped quietly.
- Files are uploaded in parts, so big files survive a weak connection. For very big files on the same machine there is a command, `flask media-add`.
- **Limits are settings, and they change D165:**
  - 4 GB a file and 20 GB a company by default. D165 said at most 500 MB, which a 30-minute talk does not fit.
  - Files are deleted 7 days after delivery.

### How the AI edits (D189)

1. The words with their times become numbered phrases (P001, P002 and so on). Each phrase is marked if it has:
   - a pause before;
   - "repeat of P010" (likely a retake);
   - unsure words;
   - a private detail.
2. The Video editor reads the phrases and the brief. It writes a plan in 4 to 8 sentences, with sections. **You approve the plan before any cut.**
3. The Video editor chooses the phrases to keep by their numbers, gives a reason for each cut, and titles the sections.
4. Code does everything with numbers:
   - it turns the phrase numbers into times and never cuts inside a word;
   - it shortens pauses to the chosen pace;
   - it makes the captions from the words, lays the music under the voice, and sets the colour and the loudness;
   - it renders with ffmpeg.
5. Code checks the result (below). A failed check goes back to the editor once, then to the Studio lead.
6. The client reviews. Changes become round 2, by the rules of sprint 33.
7. A person can open the cut in DaVinci Resolve or Premiere (OpenTimelineIO), so D163's person stays possible.

This is the method of **video-use** (MIT licence, about 32,600 stars on GitHub): the AI reads the transcript instead of watching the video, writes the edit as data, and ffmpeg does the cut. We take:
- the method;
- the fields of its edit list;
- its render order;
- its colour presets;
- the 30 ms sound fades at each cut and the −14 LUFS loudness.

We do not take its need for Claude Code and for ElevenLabs.

**The code checks** (no AI scores itself):
- the length against the target;
- no cut inside a word;
- no piece shorter than 0.4 seconds;
- loudness −14 LUFS ± 1 (−16 for podcasts), peaks at most −1 dB;
- no black picture longer than half a second;
- no silence longer than the pace allows;
- captions: at most 42 characters and 2 lines, shown 1 to 7 seconds;
- the shape and size ordered;
- the file plays.

### The client review (D191)

You asked whether there is a better way than reviewing clip by clip. There is: **one video with sections**, the way professional review tools work. The client sees the whole flow and still says OK section by section.

- **Left side:** the player. "Next section" jumps on.
- **Right side:** the sections, each with its title, length and state.
- **For each section:**
  - **Looks good**, or **Change something**;
  - **Comment here** pins the comment to the exact second;
  - chips for the kind of change: cut this, keep more, wrong word, sound, picture;
  - a field to retype the heading.
- **At the end:** **Approve all** or **Send my changes**.
- Comments sent on WhatsApp with times ("at 2:15 remove…") can be pasted and become the same list.
- Code maps each second to its section and phrases. Retyped headings are changed by code, with no AI.
- Nothing changes without your press (D81). A round beyond the quote asks you first (sprint 33).
- Until the app is online, you open the **client view** inside the app, for example with the client on a call. The public review link is built but switched off, like the order page (D162).

### The voice copy (D187, D188)

- **Both engines, as you chose:**
  - **Chatterbox** (Resemble AI, MIT licence): 23 languages, Hindi among them; a 5 to 10 second sample; a hidden watermark. It runs on the machine: fast with an NVIDIA card, slow on your laptop.
  - **ElevenLabs:** built, but **off until you add your own key**. It costs about $5 to $22 a month on their plans.
- Speech to text works the same way: faster-whisper (MIT) on the machine, and ElevenLabs Scribe behind the same switch.
- **Nothing without consent.** The speaker records one sentence of OK. That sentence is also the voice sample. The copy is used only for that client's videos, and the client can take the OK back.
- **Labelled.** The delivery notes say which parts are an AI copy of whose voice. The client is reminded of YouTube's rule to disclose realistic synthetic voices.
- **Never used:** models whose licence forbids business use: XTTS-v2 (Coqui licence, non-commercial) and the F5-TTS weights (CC-BY-NC).
- A standard AI voice (not anyone's copy) is Chatterbox's own voice.

## The social media team (D197)

- **Social media manager (Zoya)**, AI, leads the team.
  - A month's plan: which finished videos and shorts go where, and when. It chooses from lists.
  - It asks the video team for shorts through an internal order.
- **Post writer (Nikhil)**, AI: captions, descriptions, hashtags and titles for each platform. The rules of each platform are in data.
- **A calendar and a "ready to post" pack:** the files, the texts, copy buttons. **You post** (D103), then press "I posted it".
- **Numbers:** you upload the export of YouTube Studio, Instagram or LinkedIn, and the Analyst's tools say what worked.
- Not now:
  - posting by itself, which needs the server and the platforms' approval: a decision after going online;
  - the code of Postiz, which is AGPL and so not copied.
- The same team works for Owner 1's candles, with photos instead of videos.

## Management, HR and the Researcher (D196)

- **Teams in the catalog.** Each team lists:
  - its posts and its workflows;
  - the recipes it switches on;
  - what it needs (packs, machine abilities);
  - its credits a month, estimated by code.
- **The management workflow**, every week, led by the CEO:
  1. the Analyst's numbers;
  2. the health of each team, by code: late work, failed checks, rounds, cost against budget;
  3. the CEO's proposals, chosen from lists: add a team, add a post, switch a workflow on or off, change a setting;
  4. cards for you. You press (D81).
- **HR (Pooja)** turns a proposal into a team card. After your "Add these" it sets up the posts, job cards and workflows, and a first-week list for people.
- **The Researcher (Vikram)** answers "which teams and posts does a business like mine need?" from our research library of about 20 kinds of business. Web search comes only after a stop, with your yes (D169).
- **The catalog panel** in the office: drag a team or a post onto a room, and its card opens; Add is your press. Next to it, the chart of who leads whom. At stop C you choose one of three drafts (D170).
- **One team asks another:** an internal order (no money), which shows on both teams' boards.

## The analyst's toolbox (D195)

You asked how the AI version of Excel and charts should work. My answer from the research:

- **One store: Postgres.** The company's records are already there, kept per company and copied every night.
  - pandas is the right tool for data of this size. DuckDB is a fast companion for big analysis. We add it later only if uploads grow big.
  - The pattern that works for AI analysts: the AI picks the inputs, tested code computes, and the AI explains the result.
- **Datasets:** named, read-only views of a company's records, such as money, sales, orders, jobs, stock, AI work and cost, video work, and uploaded tables. Packs register them, as they register key numbers today.
- **Functions** written and tested once with pandas and numpy:
  - total, trend, compare two periods, top N, share;
  - moving average, a simple forecast (labelled "a rough guess"), outliers;
  - Pareto (the few that make most), funnel, repeat customers, earnings an hour.
- **The AI never writes code (D122).** It chooses the dataset, the function and its settings from lists; code computes; the AI writes 2 or 3 sentences. Every number in them is checked (D31).
- **Results are kept**, so the CEO sees this week against last week.
- **Excel and CSV in and out:**
  - upload a sheet → a dataset;
  - download a table with a real Excel chart in it;
  - charts on the page as well.
- **The price check** from group 5 comes here: for each service in a month, the orders, average price, rounds, days and earnings an hour → a price card for you.

## Open source we use (D193)

Code is taken only under MIT, Apache 2.0, BSD or public domain, and the notice goes into `THIRD_PARTY_NOTICES.md`. Ideas may come from anywhere. Each licence is read again before use.

| Need | Project | Licence | How |
| --- | --- | --- | --- |
| The editing method, edit list, render order, colour presets | browser-use/video-use | MIT | Method and small parts, with the notice |
| Words with times | faster-whisper | MIT | Dependency (`media` extra) |
| Shots in extra footage | PySceneDetect | BSD-3 | Dependency (`media` extra) |
| Ideas for cutting silence | auto-editor | public domain | Ideas only; ffmpeg does it |
| Open the cut in Resolve or Premiere | OpenTimelineIO | Apache 2.0 | Dependency, if it installs on our Python; otherwise our own EDL file |
| Voice copy | Chatterbox (Resemble AI) | MIT | Dependency (`voice` extra) or a separate small process |
| Faces for the 9:16 crop | OpenCV (YuNet face model) | Apache 2.0 (model: check) | Dependency |
| Ideas for translated captions and dubbing | VideoLingo | Apache 2.0 | Later (backlog) |
| Data | pandas, numpy | BSD-3 | Dependency (44) |
| Excel | openpyxl | MIT | Dependency (44) |
| Charts | Chart.js (PrimeVue Chart) | MIT | Dependency (44) |

**Not used:**
- XTTS-v2 and the F5-TTS weights: non-commercial.
- Postiz and OpenChatCut: AGPL.
- InsightFace models: non-commercial.
- The pyannote speaker models: they need your own account and your OK of their terms, so they stay off by default.
- edge-tts: unofficial.

## The sprints

| Sprint | Name | Checkpoint | Board |
| --- | --- | --- | --- |
| 34 | **Finish group 5, and clean out** | The two posts measured again; the sample studio; the Order form page and the "Wrong results" list; unused code, files and dependencies removed, with a report | [full](sprints/sprint-34.md) |
| 35 | **An organised project** | The new tree; `docs/structure.md`; a README in each top folder; everything green after each move | [full](sprints/sprint-35.md) |
| 36 | **Workflows v2** | A test workflow runs through all four kinds of steps; quote and restock run as before; "playbook" is gone from code and screens | [full](sprints/sprint-36.md) |
| 37 | **The media desk** | A 3-minute sample talk on this laptop becomes phrases (the retake marked) and pictures; the Machines page says what this laptop cannot do and why | [full](sprints/sprint-37.md) |
| 38 | **The video brief** | 10 client messages give the right kind and the right questions; the sample's doubts reach the client through Kavya; code picks the workflow | [full](sprints/sprint-38.md) |
| 39 | **The AI editor: talking-head videos** | The sample is cut right after your OK of the plan; all checks green; files for Resolve/Premiere; the editor passes 19 of 20 | [full](sprints/sprint-39.md) |
| 40 | **The client review** | Section by section, comments at a second, a new heading; round 2 after your press; approved → delivery; works on a phone | [full](sprints/sprint-40.md) |
| | **Stop C** | You edit your own talking-head video from start to end; you choose an office-panel draft | |
| 41 | **Shorts and thumbnails** | 3 shorts from the sample in 9:16, with big captions inside the safe area; a thumbnail | [outline](sprints/sprint-41.md) |
| 42 | **Podcasts** | A sample 2-person podcast gets speakers, chapters, notes, and clips made by the shorts workflow | [outline](sprints/sprint-42.md) |
| 43 | **Your voice: the voice copy and story videos** | With consent: a 1-minute story narrated in the speaker's voice copy; without a model: a clear wait | [outline](sprints/sprint-43.md) |
| | **Stop D** | Shorts, a podcast and a story video, on a strong machine if you have one | |
| 44 | **The analyst's toolbox** | Ten questions answered with the right tool and checked numbers; charts; Excel in and out; the price check | [outline](sprints/sprint-44.md) |
| 45 | **Management sets up teams** | The CEO's weekly proposals; HR sets up a team after your press; the catalog panel and the chart | [outline](sprints/sprint-45.md) |
| 46 | **The social media team** | Added through 45; a month's plan, a ready-to-post pack, shorts ordered from the video team, numbers from an export | [outline](sprints/sprint-46.md) |
| 47 | **Your own agent, and versions** | You make a post from tested parts; it is on probation and measured on your 5 examples; versions with "go back" | [outline](sprints/sprint-47.md) |
| | **Stop E** | Everything; then the push and the merge after your yes | |

- The boards of 34 to 40 are written in full now.
- The boards of 41 to 47 are outlines. The build chat writes each one out in full before it builds it, with an Opus helper for the hardest part (D201). By then it knows how 36 to 40 turned out.

## What it costs

- **Building:** only your Claude plan, as before.
- **Measuring** the new posts and the two old ones with Claude Haiku 5.5: at most **$1 for the whole group** (D199). The chat stops and asks if it would go over.
- **Real use:**
  - Editing one talking-head video takes a few model calls with Haiku, about 1 to 3 US cents, paid from the company's credits.
  - Transcribing on the machine is free.
- **ElevenLabs:** nothing, until you add your own key. After that, their prices (about $5 to $22 a month).
- **Disk space:** the media extra and the voice model take about 5 to 8 GB. The chat installs the voice model on this laptop only with at least 10 GB free, for one short test.
- Nothing is ordered or paid outside, and no outside account is made.

## What changes in the rules

| Rule today | The change | Decision |
| --- | --- | --- |
| Videos at most 500 MB (D165) | A setting: 4 GB a file, 20 GB a company; deleted 7 days after delivery; a command for big local files | D186 |
| Code-made cuts only after stop A with your yes (D163) | Yes, given: the AI editor cuts, after your OK of the plan | D189 |
| Words of a trade only in data | Media code may use the technical words of media (video, audio, frame, subtitle, caption, clip); the words a client reads stay in data | D194 |
| Speech to text needs a paid service (group 5 plan) | Free on the machine; ElevenLabs as a switch | D187 |
| "Playbook" | "Workflow" everywhere, except database names | D180 |
| Files of a client's voice | A voice copy only with the speaker's recorded consent; labelled | D188 |

## What stays out, and where it goes

| What | Why | When |
| --- | --- | --- |
| Posting to social media by itself | Needs the server and the platforms' approval | After going online, your decision |
| Promo, wedding and film workflows | One kind at a time (D190) | After stop E, one by one |
| Dubbing a video into another language in the speaker's voice | Big; needs the voice copy first | Backlog (VideoLingo ideas) |
| The AI looking at pictures around each cut | Talking-head cuts are hidden with zooms by code first | Backlog |
| DuckDB | Not needed at this size | When uploads grow |
| The AI writing its own analysis code | Against D122 | Only if you change D122 one day |
| The public order page and public review link, switched on | Needs the server | With going online |
| The server itself | Needs your hands and money | The group after this one |

## Decisions

D176 to D201 are written into [decisions.md](decisions.md) with their reasons.

| # | Decision |
| --- | --- |
| D176 | Group 6 (sprints 34 to 47) replaces sprints 34 to 36 of group 5 and takes over their content |
| D177 | Quality before speed: the demo date moved four months; no sprint is cut short to meet a date |
| D178 | The folder layout of this plan: `backend/catalog/`, `app/engine/`, services grouped by area, tests like the code, `docs/structure.md` |
| D179 | Cleaning out: only what is proven unused; tables and columns never dropped; plan history kept |
| D180 | "Workflow" replaces "playbook" in code and on screens; database names stay |
| D181 | Workflows v2: work, job, wait and workflow steps; conditions; runs about one thing; versions; code decides every next step |
| D182 | No outside workflow engine; their ideas are taken |
| D183 | Abilities are our skills; tools are typed functions behind the gate; no SKILL.md files |
| D184 | PrimeVue stays; no Bootstrap |
| D185 | The media desk: its own queue and worker, possibly on another machine; machines say what they can do; nothing is skipped quietly |
| D186 | Media limits are settings: 4 GB a file, 20 GB a company, deleted 7 days after delivery (changes D165) |
| D187 | Speech to text and voice copy: free engines on the machine and an ElevenLabs switch, off until Mohit adds a key; tests call neither |
| D188 | A voice copy only with the speaker's recorded consent, only for that client, labelled; no non-commercial models |
| D189 | The AI editor works from the words (video-use's method); your OK of the plan before any cut; code cuts, renders and checks (D163 answered) |
| D190 | Kinds of video one at a time, each at 19 of 20 before the next: talking-head, shorts, podcasts, story; code picks the workflow |
| D191 | The client review: one video in sections, comments at a second, headings retyped, your press for every change |
| D192 | The video brief branches by kind and asks only what changes the edit; doubts with defaults go through Support |
| D193 | Open source: code only under MIT, Apache 2.0, BSD or public domain, with notices |
| D194 | Media code may use the technical words of media; the words a client reads stay in data |
| D195 | The analyst's toolbox: Postgres, pandas and numpy functions chosen from lists, results kept, Excel in and out |
| D196 | Teams from the catalog; the CEO's weekly management workflow proposes; HR sets up; internal orders between teams |
| D197 | The social media team plans and writes; the owner posts |
| D198 | Own posts and own copies of workflows as versioned definitions in the database, on probation, measured on the owner's examples |
| D199 | Measuring: up to $1 with Haiku for the group, the Studio lead's two cases and the Receptionist included |
| D200 | Stops C (after 40), D (after 43) and E (after 47); push and merge only after Mohit's yes at each |
| D201 | Boards 34 to 40 in full now; 41 to 47 as outlines that the build chat writes out first; building with Sonnet 5.5 at medium effort |
