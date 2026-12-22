"""``media-add``: copy big local files into the media folder, with the same checks as the page."""

from __future__ import annotations

import uuid
from pathlib import Path

import click
from flask.cli import with_appcontext

from app.core.errors import AppError
from app.core.history import Actor
from app.engine.tools.media import uploads
from app.models.media import MEDIA_ROLES


@click.command("media-add")
@click.argument("owner_type")
@click.argument("owner_id", type=click.UUID)
@click.argument("files", nargs=-1, required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--company", "company_id", required=True, type=click.UUID, help="The company id.")
@click.option("--role", default="unknown", type=click.Choice(MEDIA_ROLES), show_default=True)
@with_appcontext
def media_add_command(
    owner_type: str, owner_id: uuid.UUID, files: tuple[str, ...], company_id: uuid.UUID, role: str
) -> None:
    """Copy FILES to the order (or other thing) OWNER_ID of OWNER_TYPE."""
    failed = 0
    for each in files:
        try:
            media = uploads.add_local(
                company_id,
                Path(each),
                owner_type=owner_type,
                owner_id=owner_id,
                role=role,
                actor=Actor(kind="user", id="media-add"),
            )
        except AppError as error:
            failed += 1
            click.echo(f"{Path(each).name}: {error.message}", err=True)
            continue
        seconds = f", {media.duration:.1f} s" if media.duration else ""
        click.echo(f"{media.name}: {media.kind}{seconds}, {media.size} bytes, id {media.id}")
    if failed:
        raise SystemExit(1)


@click.command("media-speakers-score")
@click.option("--company", "company_id", required=True, type=click.UUID, help="The company id.")
@click.option("--file", "file_id", required=True, type=click.UUID, help="The main file's id.")
@click.option("--expected", required=True, type=click.Path(exists=True, dir_okay=False))
@with_appcontext
def media_speakers_score_command(company_id: uuid.UUID, file_id: uuid.UUID, expected: str) -> None:
    """Score the speakers of the newest words of a file against a made-up sample's expected.json."""
    import json

    from app.engine.tools.media import store, transcribe
    from app.engine.tools.media.phrases import phrase_list
    from app.engine.tools.media.speakers import score_speakers

    made = json.loads(Path(expected).read_text(encoding="utf-8"))
    main = store.get_media(company_id, file_id)
    transcript = transcribe.latest(company_id, main)
    if transcript is None or not transcript.phrases:
        raise SystemExit("This file has no words yet.")
    # The sample says who by a letter; the file says it by a key; both are put on the names
    found = (main.attributes or {}).get("speakers", {}).get("names", {})
    lines = [{**each, "who": made["names"].get(each["who"], each["who"])} for each in made["lines"]]
    phrases = phrase_list(transcript)
    for each in phrases:
        each.speaker = found.get(each.speaker, each.speaker)
    right, counted = score_speakers(phrases, lines)
    click.echo(f"{right} of {counted} phrases right ({100 * right / max(counted, 1):.0f}%)")
