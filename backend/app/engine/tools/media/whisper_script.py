"""Writes the words of a sound with faster-whisper, in a Python of its own (``WHISPER_PYTHON``).

It imports nothing of the app, so it runs in any environment that has faster-whisper:
``python whisper_script.py AUDIO MODEL LANGUAGE|auto`` prints one JSON object.
"""

import json
import sys


def main(audio: str, model_name: str, language: str) -> dict:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_name, device="auto", compute_type="auto")
    segments, info = model.transcribe(
        audio,
        language=None if language == "auto" else language,
        word_timestamps=True,
        vad_filter=True,
    )
    words = [
        {
            "text": word.word.strip(),
            "start": round(word.start, 3),
            "end": round(word.end, 3),
            "confidence": round(word.probability, 3),
            "speaker": None,
        }
        for segment in segments
        for word in (segment.words or [])
        if word.word.strip()
    ]
    return {"language": info.language, "words": words}


if __name__ == "__main__":
    print(json.dumps(main(*sys.argv[1:4])))
