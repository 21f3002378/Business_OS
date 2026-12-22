# ruff: noqa: F811
"""S43-11: a narrated video says that its voice is AI: in the delivery notes, in the description
and in the reminder with the message. Code writes these lines, never the model."""

from test_video_story_render import _edit, _ready
from test_video_story_voice import USER, desk  # noqa: F401

from app.engine.catalog.paths import catalog_file
from app.packs.client_work import deliveries
from app.packs.video import cutting, narrated, reviewing


def _built(desk, **plan):
    cut = _ready(desk)
    cut.plan = {"text": "x", "voice": "standard", "language": "en", **plan}
    cut.edit_list = _edit(desk, cut)
    cut.edit_list["told"] |= {"copy": cut.plan["voice"] == "copy", "engine": "chatterbox"}
    cut.state = "cut"
    return cut


def test_a_copy_names_the_speaker_and_the_consent_day(desk):
    row = desk.valid_consent()
    cut = _built(desk, voice="copy", consent_id=str(row.id))
    notes = reviewing.delivery_notes(desk.studio.company_id, desk.enquiry.id)
    assert "AI copy of Asha's voice" in notes
    assert row.checked_at.date().isoformat() in notes
    assert "Chatterbox" in notes and "watermark" in notes
    assert "captions are made from the written lines of the script" in notes
    assert narrated.is_narrated(cut)


def test_standard_voice_is_labelled_as_nobodys_copy(desk):
    _built(desk)
    notes = reviewing.delivery_notes(desk.studio.company_id, desk.enquiry.id)
    assert "standard AI voice; it is nobody's copy" in notes
    assert "AI copy of" not in notes


def test_description_gets_the_label_line_by_code(desk):
    row = desk.valid_consent()
    cut = _built(desk, voice="copy", consent_id=str(row.id))
    cutting.keep_titles(
        desk.studio.company_id,
        desk.enquiry.id,
        "Title: A shop\nDescription: A short film.\nThumbnails: One | Two",
        actor=USER,
    )
    assert cut.titles["description"].endswith(
        "an AI copy of Asha's voice, used with their consent."
    )
    assert cut.titles["description"].startswith("A short film.")


def test_the_check_labels_is_red_when_the_description_lacks_the_line(desk):
    row = desk.valid_consent()
    cut = _built(desk, voice="copy", consent_id=str(row.id))
    # No description yet: nothing to check, code adds the line when it is written
    assert narrated.label_checks(desk.studio.company_id, cut)[0]["ok"]
    cut.titles = {"description": "A short film."}
    red = narrated.label_checks(desk.studio.company_id, cut)[0]
    assert red["key"] == "labels" and not red["ok"] and "description" in red["reason"]
    cut.titles = {
        "description": "A short film.\n" + narrated.description_label(desk.studio.company_id, cut)
    }
    assert narrated.label_checks(desk.studio.company_id, cut)[0]["ok"]
    # A standard voice needs no label check
    cut.plan = {**cut.plan, "voice": "standard"}
    cut.edit_list = {**cut.edit_list, "told": {**cut.edit_list["told"], "copy": False}}
    assert narrated.label_checks(desk.studio.company_id, cut) == []


def test_the_reminder_follows_the_message_of_a_narrated_video(desk):
    _built(desk)
    reminder = narrated.reminder_for(desk.studio.company_id, desk.enquiry.id)
    assert reminder and "AI use" in reminder[0]
    assert deliveries.extra_lines is not None
    assert narrated.reminder_for_quote in deliveries._extra_readers


def test_the_talking_head_notes_keep_their_words():
    base = catalog_file("video", "delivery.json").read_text("utf-8")
    assert (
        "The picture and the sound of the video are yours; they were only cut and joined." in base
    )
