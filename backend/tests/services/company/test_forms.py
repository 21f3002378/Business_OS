"""S31-01: the company's own order form, copied from a file and changed by the owner."""

import pytest
from sqlalchemy import select
from studio import USER, Studio
from talking import Browser

from app.core.errors import AppError
from app.extensions import db
from app.models.forms import CompanyForm
from app.services.records import forms


def _base(studio: Studio) -> str:
    return f"/api/v1/companies/{studio.company_id}/forms/order"


@pytest.fixture
def held(studio, monkeypatch):
    from app.services.company import posts

    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    posts.add_ai_post(studio.company_id, "receptionist", name=None, actor=USER)
    db.session.commit()
    return studio


def _rows(studio: Studio) -> list[CompanyForm]:
    return list(
        db.session.scalars(
            select(CompanyForm).where(CompanyForm.company_id == studio.company_id)
        ).all()
    )


def test_the_form_is_a_copy_made_when_the_post_is_first_held(studio, monkeypatch):
    from app.services.company import posts

    monkeypatch.setattr(posts, "exam_results", lambda role, work: (("ok",), True))
    assert forms.form_row(studio.company_id, "order") is None
    posts.add_ai_post(studio.company_id, "receptionist", name=None, actor=USER)
    db.session.commit()

    row = forms.form_row(studio.company_id, "order")
    assert row is not None and row.version == 1 and row.fields
    assert forms.form_for(studio.company_id, "order").version == 1


def test_a_change_is_the_next_version_and_the_old_one_stays(held):
    forms.change_form(held.company_id, "order", use_file="order_video", actor=USER)
    db.session.commit()
    first = forms.form_for(held.company_id, "order")
    fields = [dict(each) for each in forms.as_page(held.company_id, "order")["fields"]]
    fields[0]["label"] = "What do you want made"
    forms.change_form(held.company_id, "order", fields=fields, actor=USER)
    db.session.commit()

    assert forms.form_for(held.company_id, "order").version == first.version + 1
    assert len(_rows(held)) >= 2


def test_limits_and_secret_labels_are_refused(held):
    forms.change_form(held.company_id, "order", use_file="order_design", actor=USER)
    db.session.commit()
    page = forms.as_page(held.company_id, "order")
    fields = [dict(each) for each in page["fields"]]
    with pytest.raises(AppError):
        forms.change_form(held.company_id, "order", fields=[], actor=USER)
    with pytest.raises(AppError):
        forms.change_form(held.company_id, "order", fields=fields * 10, actor=USER)
    secret = [*fields, {"key": "pw", "label": "Your password", "kind": "text"}]
    with pytest.raises(AppError):
        forms.change_form(held.company_id, "order", fields=secret, actor=USER)
    with pytest.raises(AppError):
        forms.change_form(held.company_id, "order", use_file="nothing", actor=USER)


def test_the_owner_reads_and_changes_it_over_the_api(app, held):
    forms.change_form(held.company_id, "order", use_file="order_video", actor=USER)
    db.session.commit()
    owner = Browser(app)
    shown = owner.get(_base(held))
    assert shown.status_code == 200 and shown.json["fields"]
    again = owner.put(_base(held), {"use_file": "order_design"})
    assert again.status_code == 200 and again.json["version"] == shown.json["version"] + 1
    assert owner.get(f"/api/v1/companies/{held.company_id}/forms/nothing").status_code == 404


def test_other_companies_and_staff_cannot_reach_it(app, studio):
    from conftest import make_user

    with app.app_context():
        make_user(app, "stranger@example.com")
    stranger = Browser(app, "stranger@example.com")
    assert stranger.get(_base(studio)).status_code in (403, 404)
    assert stranger.put(_base(studio), {"use_file": "order_video"}).status_code in (403, 404)


def test_the_owner_keeps_the_branching_of_the_video_form_and_cannot_break_it(held):
    forms.change_form(held.company_id, "order", use_file="order_video", actor=USER)
    db.session.commit()
    page = forms.as_page(held.company_id, "order")
    assert page["sections"] and any(each.get("show_when") for each in page["fields"])
    fields = [dict(each) for each in page["fields"]]
    forms.change_form(held.company_id, "order", fields=fields, actor=USER)
    db.session.commit()
    assert forms.form_for(held.company_id, "order").sections
    broken = [dict(each) for each in fields]
    broken[2]["show_when"] = {"field": "nothing_like_it", "in": ["a"]}
    with pytest.raises(AppError, match="unknown field"):
        forms.change_form(held.company_id, "order", fields=broken, actor=USER)
