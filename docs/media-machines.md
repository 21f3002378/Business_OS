# Media machines

Video work (probe, cut, words, pictures, voice) is heavy. It does not run in the normal worker.
It runs in a **media worker**, which listens only to the queue `media`, one job at a time.

## Start a media worker

On this laptop, in `backend` with the virtual environment active (Windows needs `-P solo`):

```powershell
celery -A wsgi.celery_app worker -P solo -Q media -c 1 -n media@%h -l INFO
```

The normal worker must name its queues, so that it never takes media jobs:

```powershell
celery -A wsgi.celery_app worker -P solo -Q interactive,background -l INFO
```

## A stronger machine

Another computer with a graphics card does the words about ten times faster. It needs:

1. The same code and the same `.env` (database and Redis addresses of the main machine; the
   databases must be reachable from there).
2. The same `MEDIA_DIR`. For now the files must be on the same machine, or in a folder both machines
   see (a network share). A store in the cloud comes with going online.
3. ffmpeg on the PATH (or `FFMPEG_PATH`), and `pip install -e ".[media]"`.
4. The command above. Give each machine its own name after `-n`.

Each media worker writes a row in the table of machines when it starts and every minute: its
ffmpeg, cores, memory, graphics card, free disk, the engines it has. The page **Machines** in the
control room shows what each machine can and cannot do, and the fix for each "cannot". A job that
no machine can do waits and says why; it is never skipped quietly.

## What the settings are

See the media part of `.env.example`: `MEDIA_DIR`, the limits, `FFMPEG_PATH`, `WHISPER_MODEL`,
`WHISPER_PYTHON`, `VOICE_ENGINE`, `VOICE_PYTHON`. `ELEVENLABS_API_KEY` stays empty until the
owner of the app decides; the key is never shown anywhere.
