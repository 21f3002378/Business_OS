"""Sprint 28: files the owner keeps, and what of them may reach a model."""

from __future__ import annotations

import base64
import io
import zipfile

import pytest
from sqlalchemy import func, select
from talking import Browser

from app.core.errors import AppError, ValidationFailedError
from app.core.history import Actor
from app.core.names import Names
from app.core.scope import scoped
from app.extensions import db
from app.models.files import CompanyFile, CompanyFilePiece
from app.models.history import AuditEntry
from app.services.accounts import data_export
from app.services.company.companies import get_company
from app.services.records import files
from app.workforce import talk_looks
from conftest import make_company, make_staff, make_user

RULE = b"Return rule: a candle can come back within 7 days with the bill."
SECRET = b"Return plan of the owner: the landlord offered a lower rent for the shop."


@pytest.fixture
def shop(app, ctx, owner_id):
    company = make_company(app, owner_id)
    return company, Actor(kind="user", id=str(owner_id)), owner_id


def keep(company, actor, name, content, allowed=False):
    found = files.add(company, name, content, department_key=None, actor=actor)
    if allowed:
        files.change(company, found.id, actor=actor, ai_may_read=True)
    return found.id


def said(company, question):
    seen = talk_looks.owner_files(get_company(company), question, Names(company))
    return str(seen.facts), seen


def test_a_new_file_may_not_be_read_by_the_ai(shop):
    company, actor, _ = shop
    keep(company, actor, "Return rule.txt", RULE)
    assert files.search(company, "What is our return rule?") == []
    assert not files.any_to_read(company)


def test_only_an_allowed_file_reaches_the_facts(shop):
    company, actor, _ = shop
    keep(company, actor, "Return rule.txt", RULE, allowed=True)
    keep(company, actor, "Private.txt", SECRET)
    text, seen = said(company, "What is our return rule?")
    assert "within 7 days" in text
    assert "landlord" not in text and "Private" not in text
    assert [source.label for source in seen.sources] == ["Return rule.txt"]


def test_switching_off_stops_it_at_once(shop):
    company, actor, _ = shop
    file_id = keep(company, actor, "Return rule.txt", RULE, allowed=True)
    files.change(company, file_id, actor=actor, ai_may_read=False)
    assert files.search(company, "return rule") == []


def test_the_look_is_offered_only_when_there_is_a_file_to_read(shop):
    company, actor, _ = shop
    look = next(each for each in talk_looks.CORE_LOOKS if each.key == "files")
    assert not look.there(get_company(company))
    keep(company, actor, "Return rule.txt", RULE, allowed=True)
    assert look.there(get_company(company))


def test_phone_numbers_and_addresses_are_taken_out(shop):
    company, actor, _ = shop
    text = b"Return rule: call 98765 43210 or write to owner@example.com first."
    keep(company, actor, "Return rule.txt", text, allowed=True)
    found, _ = said(company, "return rule")
    assert "43210" not in found and "owner@example.com" not in found


def test_at_most_three_pieces_go_into_an_answer(shop):
    company, actor, _ = shop
    long = ("\n".join(f"Return rule number {n} " + "word " * 40 for n in range(200))).encode()
    keep(company, actor, "Rules.txt", long, allowed=True)
    found = files.search(company, "return rule")
    assert len(found) == 3
    assert sum(len(each.text) for each in found) <= 4500


@pytest.mark.parametrize("question", ["", "  ", "'; drop table x; --", "a & | ! (b):*", "\\"])
def test_odd_questions_are_only_words(shop, question):
    company, actor, _ = shop
    keep(company, actor, "Return rule.txt", RULE, allowed=True)
    files.search(company, question)


def test_another_company_finds_nothing(app, shop):
    company, actor, _ = shop
    keep(company, actor, "Return rule.txt", RULE, allowed=True)
    other = make_company(app, make_user(app, "other@example.com"), name="Other Co")
    assert files.search(other, "return rule") == []


@pytest.mark.parametrize(
    ("name", "content", "words"),
    [
        ("empty.txt", b"", "empty"),
        ("photo.pdf", b"\x89PNG\x00\x00", "cannot be read"),
        ("broken.pdf", b"%PDF-1.4 nothing here", "cannot be read"),
        ("big.txt", b"a" * (files.MOST_BYTES + 1), "larger than 2 MB"),
    ],
)
def test_a_file_that_cannot_be_kept_is_refused_in_plain_words(shop, name, content, words):
    company, actor, _ = shop
    with pytest.raises(ValidationFailedError) as error:
        keep(company, actor, name, content)
    assert words in error.value.message


def _pdf(password=None, pages=1) -> bytes:
    from pypdf import PdfWriter

    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=200, height=200)
    if password:
        writer.encrypt(password)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def test_a_locked_pdf_is_refused(shop):
    company, actor, _ = shop
    with pytest.raises(ValidationFailedError) as error:
        keep(company, actor, "locked.pdf", _pdf(password="x"))
    assert "password" in error.value.message


def test_a_pdf_with_too_many_pages_is_refused(shop):
    company, actor, _ = shop
    with pytest.raises(ValidationFailedError) as error:
        keep(company, actor, "long.pdf", _pdf(pages=51))
    assert "50 pages" in error.value.message


def test_a_scan_without_words_is_refused(shop):
    company, actor, _ = shop
    with pytest.raises(ValidationFailedError) as error:
        keep(company, actor, "scan.pdf", _pdf())
    assert "no words" in error.value.message


def test_the_kind_comes_from_the_bytes_not_the_name():
    assert files.read("page.html", b"<script>alert(1)</script>")[0] == "txt"


def test_no_more_than_the_allowed_number_of_files(shop, monkeypatch):
    company, actor, _ = shop
    monkeypatch.setattr(files, "MOST_FILES", 1)
    keep(company, actor, "one.txt", RULE)
    with pytest.raises(AppError) as error:
        keep(company, actor, "two.txt", RULE)
    assert error.value.code == "too_many_files"


def test_deleting_takes_the_file_and_its_pieces_and_keeps_no_name(shop):
    company, actor, _ = shop
    file_id = keep(company, actor, "Return rule.txt", RULE, allowed=True)
    files.remove(company, file_id, actor=actor)
    for model in (CompanyFile, CompanyFilePiece):
        assert db.session.scalar(select(func.count()).select_from(model)) == 0
    history = db.session.scalars(
        scoped(AuditEntry, company).where(AuditEntry.action.like("file.%"))
    ).all()
    assert history and "Return" not in str([each.details for each in history])


def test_the_files_are_in_the_export(shop):
    company, actor, owner_id = shop
    file_id = keep(company, actor, "Return rule.txt", RULE)
    with zipfile.ZipFile(io.BytesIO(data_export.build(company, owner_id))) as archive:
        assert archive.read(f"files/{file_id}/Return rule.txt") == RULE


def test_the_owner_uploads_downloads_and_deletes(app, shop):
    company, _, _ = shop
    owner = Browser(app)
    base = f"/api/v1/companies/{company}/files"
    body = {"name": "Return rule.txt", "content_base64": base64.b64encode(RULE).decode()}
    made = owner.post(base, body)
    assert made.status_code == 201, made.get_json()
    assert made.get_json()["ai_may_read"] is False
    file_id = made.get_json()["id"]
    got = owner.get(f"{base}/{file_id}/download")
    assert got.status_code == 200 and got.data == RULE
    assert got.headers["Content-Disposition"].startswith("attachment")
    assert owner.delete(f"{base}/{file_id}").status_code == 200
    assert owner.get(f"{base}/{file_id}/download").status_code == 404


def test_staff_get_no_files(app, shop):
    company, _, _ = shop
    make_staff(app, company)
    staff = Browser(app, "staff@example.com")
    assert staff.get(f"/api/v1/companies/{company}/files").status_code == 403
