"""S37-02: ``flask media-add`` copies local files in, with the same checks as the page."""

import uuid

from media import clip, needs_ffmpeg

from app.engine.tools.media import store
from app.extensions import db
from app.models.media import MediaFile

pytestmark = needs_ffmpeg


def test_the_command_copies_a_file_in_and_refuses_one_that_is_not_media(
    app, company_id, tmp_path, monkeypatch
):
    monkeypatch.setitem(app.config, "MEDIA_DIR", str(tmp_path / "media"))
    good = clip(tmp_path / "talk.mp4")
    bad = tmp_path / "notes.mp4"
    bad.write_text("not a video at all " * 20)
    order = uuid.uuid4()
    run = app.test_cli_runner()

    ok = run.invoke(
        args=[
            "media-add",
            "order",
            str(order),
            str(good),
            "--company",
            str(company_id),
            "--role",
            "main",
        ]
    )
    assert ok.exit_code == 0, ok.output
    assert "talk.mp4: video" in ok.output

    refused = run.invoke(
        args=["media-add", "order", str(order), str(bad), "--company", str(company_id)]
    )
    assert refused.exit_code == 1
    assert "cannot be read" in refused.output

    (media,) = db.session.query(MediaFile).all()
    assert media.role == "main" and store.path_of(media).exists() and good.exists()
