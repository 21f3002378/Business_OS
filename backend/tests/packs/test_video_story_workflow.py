# ruff: noqa: F811
"""S43-10: the workflow of a narrated video, what starts it, and the answers of its doubts."""

import json

from test_video_story_voice import desk  # noqa: F401

from app.engine.catalog.paths import catalog_dir, catalog_file
from app.engine.catalog.workflow_doc import WorkflowDoc
from app.extensions import db
from app.models.history import AuditEntry  # noqa: F401
from app.packs.video import narrated
from app.packs.video.models import VideoDoubt
from app.packs.video.narrated import answered, mode_of, narration_of


def _workflow(key):
    return json.loads(catalog_file("workflows", f"{key}.json").read_text("utf-8"))


def test_the_workflow_is_valid_and_its_steps_follow_the_board():
    document = _workflow("video_story")
    WorkflowDoc.model_validate(document)
    assert [each["key"] for each in document["steps"]] == [
        "files", "doubts", "answers", "script", "script_ok", "voice", "shots", "build",
        "preview", "check", "titles", "final_ok", "final",
    ]  # fmt: skip
    for start in document["starts_when"]:
        assert start["filter"] == {"kind": "story"}
    roles = {each["role"] for each in document["steps"] if each["kind"] == "work"}
    assert roles == {"story_writer"}


def test_no_other_workflow_starts_for_a_narrated_video():
    for path in catalog_dir("workflows").glob("*.json"):
        if path.stem == "video_story":
            continue
        for start in json.loads(path.read_text("utf-8")).get("starts_when", []):
            if start["event_type"].startswith("video."):
                assert (start.get("filter") or {}).get("kind") != "story", path.stem


def _doubt(desk, key, answer):
    db.session.add(
        VideoDoubt(
            company_id=desk.studio.company_id,
            enquiry_id=desk.enquiry.id,
            key=key,
            source="code",
            about=[],
            question="?",
            choices=[],
            default=answer,
            answer=answer,
            state="answered",
        )
    )
    db.session.commit()


def test_standard_voice_answer_changes_the_plan_not_the_brief(desk):
    desk.brief()
    company_id, enquiry_id = desk.studio.company_id, desk.enquiry.id
    narration, details = narration_of(company_id, enquiry_id)
    assert mode_of(company_id, enquiry_id, narration, details) == "copy"
    _doubt(desk, "no_voice_consent", "standard_voice")
    assert answered(company_id, enquiry_id, "no_voice_consent") == "standard_voice"
    assert mode_of(company_id, enquiry_id, narration, details) == "standard"
    # The brief still says a copy
    assert narrated.narrator_mode(narration, details) == "copy"

    class Context:
        pass

    context = Context()
    context.company_id, context.member_id = company_id, "00000000-0000-0000-0000-000000000001"
    context.input = {"enquiry_id": str(enquiry_id)}
    narrated.keep_script(context, None, {"text": "A shop opened. Tea was ready. People came."})
    from app.packs.video import cutting

    assert cutting.latest_cut(company_id, enquiry_id).plan["voice"] == "standard"
