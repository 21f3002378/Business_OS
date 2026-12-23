"""Numbers from the platforms' exports: the workflow ``social_stats`` (S46-10, D290).

The owner uploads an export (CSV or Excel) through the sheet path of sprint 44, unchanged
(``sheets.look`` and ``sheets.save``, D261). Code recognises the platform by its column names
(``catalog/social/exports.json``); anything else is refused before it is saved. A saved export
emits ``social.export_saved``, which starts ``social_stats`` about the sheet:

- ``social.read_export`` matches each row (a total row anywhere is left out) to a posted post: by
  the link the owner gave at **I posted it**, else by the platform, the first 40 letters of the
  title and the day within 2 days. The numbers go into the post (the newest export wins); rows
  that match no post count as other posts and are kept with the sheet.
- ``social.what_worked`` runs the fixed analyses of ``catalog/social/what_worked.json`` with the
  Analyst's functions on the dataset ``social_posts``: code alone, no model (D122). Each answer is
  kept, and its sentences become the fact lines of Zoya's next plan.
"""

from __future__ import annotations

import json
import re
import uuid
from collections.abc import Mapping
from datetime import date, datetime
from functools import lru_cache
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from app.core.errors import AppError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.task_kinds import TaskContext
from app.core.transaction import transaction
from app.engine.catalog.paths import catalog_file
from app.engine.tools.jobs import JobFailed
from app.extensions import db
from app.models.analysis import AnalysisSheet
from app.models.company import CompanyPack
from app.models.work import Task
from app.packs.social.leading import register_headline
from app.packs.social.models import SocialPost
from app.packs.social.platforms import platforms, said, word, words
from app.services.records import sheets

WORKFLOW = "social_stats"
SAVED = "social.export_saved"
READ = "social.export_read"
WORKED = "social.what_worked"
READ_JOB = "social.read_export"
WORKED_JOB = "social.what_worked"
# In the sheet's attributes: {"platform", "rows", "matched", "other": [...]}
SHEET_KEY = "social"
# In the social pack row's attributes: the newest lines, one for each analysis
WHAT_WORKED = "what_worked"
TITLE_LETTERS = 40
DAYS_APART = 2
NUMBERS = ("views", "likes", "comments", "shares", "saves", "watch_hours")
Label = Annotated[str, StringConstraints(min_length=1, max_length=60)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class KindFrom(_Strict):
    column: Label
    values: dict[str, Literal["video", "clip", "photo"]]


class ExportDoc(_Strict):
    platform: str
    # Every one of these column names must be there (any case)
    recognise: tuple[Label, ...] = Field(min_length=2)
    title: Label
    day: Label
    # How the platform writes the day, tried before the sheets' own formats (a time after it)
    day_formats: tuple[Annotated[str, StringConstraints(min_length=2, max_length=30)], ...] = ()
    link: Label | None = None
    # A value that stands in the link of the post (YouTube's video id)
    id: Label | None = None
    numbers: dict[Literal[NUMBERS], Label] = Field(min_length=1)  # type: ignore[valid-type]
    kind: KindFrom | None = None
    # A video shorter than this (seconds, in that column) is a short clip
    seconds: Label | None = None
    clip_below_seconds: int | None = Field(default=None, ge=5, le=600)

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.platform not in platforms():
            raise ValueError(f"exports.json: there is no platform {self.platform!r}")
        if (self.seconds is None) != (self.clip_below_seconds is None):
            raise ValueError(f"{self.platform}: seconds and clip_below_seconds go together")
        return self


class ExportsFile(_Strict):
    about: str
    total_words: tuple[str, ...] = Field(min_length=1)
    exports: tuple[ExportDoc, ...] = Field(min_length=1)


@lru_cache(maxsize=1)
def exports_file() -> ExportsFile:
    data = json.loads(catalog_file("social", "exports.json").read_text(encoding="utf-8"))
    return ExportsFile.model_validate(data)


def exports() -> dict[str, ExportDoc]:
    return {each.platform: each for each in exports_file().exports}


def _fold(text: Any) -> str:
    return " ".join(str(text or "").split()).casefold()


def recognise(labels: list[str]) -> ExportDoc | None:
    """The platform whose export has these column names, or None."""
    have = {_fold(each) for each in labels}
    for each in exports_file().exports:
        if all(_fold(name) in have for name in each.recognise):
            return each
    return None


def hints(language: str = "en") -> list[str]:
    return [said(each, language) for each in words()["exports"]["hints"]]


# --- Upload: look, then save -----------------------------------------------------------------


def _refuse() -> None:
    raise AppError(word("errors.not_an_export"), code="not_an_export", status=422)


def look(company_id: uuid.UUID, file_name: str, content: bytes, sheet: str | None):
    """What would be saved, and the platform it is an export of. Nothing is written."""
    found = sheets.look(company_id, file_name, content, sheet)
    doc = recognise([column.label for column in found.columns])
    if doc is None:
        _refuse()
    return found, doc.platform


def save(
    company_id: uuid.UUID, file_name: str, content: bytes, sheet: str | None, *, actor: Actor
) -> tuple[AnalysisSheet, str]:
    """Keep the export as a sheet (the path of sprint 44), mark it as an export of its platform
    and emit ``social.export_saved``. A file that is no export is refused before it is saved."""
    from app.services.company.companies import get_company, today_in

    found = sheets.look(company_id, file_name, content, sheet)
    doc = recognise([column.label for column in found.columns])
    if doc is None:
        _refuse()
    name = said(
        words()["exports"]["sheet_name"],
        "en",
        platform=platforms()[doc.platform].name.en,
        day=today_in(get_company(company_id)).isoformat(),
    )
    # The day as the platform wrote it: the sheets would read 12/03 day first
    kinds = {
        column.key: "text"
        for column in found.columns
        if doc.day_formats and _fold(column.label) == _fold(doc.day)
    }
    kept = sheets.save(
        company_id, file_name, content, sheet=sheet, kinds=kinds or None, name=name, actor=actor
    )
    with transaction():
        row = db.session.scalar(
            scoped(AnalysisSheet, company_id).where(AnalysisSheet.id == kept.id).with_for_update()
        )
        row.attributes = {**(row.attributes or {}), SHEET_KEY: {"platform": doc.platform}}
        details = {"sheet_id": str(row.id), "platform": doc.platform, "rows": row.row_count}
        audit(
            company_id,
            SAVED,
            actor=actor,
            target_type="analysis_sheet",
            target_id=row.id,
            details=details,
        )
        emit_event(company_id, SAVED, {"sheet_id": str(row.id), "platform": doc.platform})
    return kept, doc.platform


# --- Reading the rows --------------------------------------------------------------------------


def _norm_link(link: Any) -> str:
    text = _fold(link)
    text = re.sub(r"^https?://", "", text).removeprefix("www.")
    return text.split("?", 1)[0].split("#", 1)[0].rstrip("/")


def _cells(sheet: AnalysisSheet) -> dict[str, int]:
    return {_fold(each["label"]): index for index, each in enumerate(sheet.columns or [])}


def is_total(row: list[Any]) -> bool:
    totals = {_fold(each) for each in exports_file().total_words}
    return any(isinstance(cell, str) and _fold(cell) in totals for cell in row)


def day_of(value: Any, doc: ExportDoc) -> date | None:
    """The day of a row: by the platform's own formats, else as the sheets read a day."""
    if isinstance(value, str):
        text = " ".join(value.split())
        for form in doc.day_formats:
            try:
                return datetime.strptime(text, form).date()
            except ValueError:
                continue
    return sheets.as_date(value)


def rows_of(sheet: AnalysisSheet, doc: ExportDoc) -> tuple[list[dict[str, Any]], int]:
    """Each row of the export in plain values, and how many total rows were left out."""
    at = _cells(sheet)

    def cell(row: list[Any], label: str | None) -> Any:
        index = at.get(_fold(label)) if label else None
        return row[index] if index is not None and index < len(row) else None

    found, totals = [], 0
    for row in sheet.rows or []:
        if is_total(row):
            totals += 1
            continue
        numbers = {}
        for key, label in doc.numbers.items():
            value = sheets.as_number(cell(row, label))
            if value is not None:
                numbers[key] = round(value, 2) if key == "watch_hours" else int(round(value))
        kind = None
        if doc.kind is not None:
            kind = doc.kind.values.get(_fold(cell(row, doc.kind.column)))
        if doc.seconds is not None:
            seconds = sheets.as_number(cell(row, doc.seconds))
            if seconds is not None:
                kind = "clip" if seconds < (doc.clip_below_seconds or 0) else "video"
        found.append(
            {
                "title": " ".join(str(cell(row, doc.title) or "").split()),
                "day": day_of(cell(row, doc.day), doc),
                "link": str(cell(row, doc.link) or "").strip() or None,
                "id": str(cell(row, doc.id) or "").strip() or None,
                "kind": kind,
                "numbers": numbers,
            }
        )
    return found, totals


def _titles_of(post: SocialPost) -> list[str]:
    clip = (post.attributes or {}).get("clip") or {}
    texts = post.texts or {}
    found = [
        str(texts.get(label) or "") for label in texts if label.casefold() in ("title", "post")
    ]
    found += [str(clip.get("title") or ""), str((post.material or {}).get("title") or "")]
    return [_fold(each)[:TITLE_LETTERS] for each in found if each.strip()]


def _post_day(post: SocialPost) -> date:
    return post.posted_at.date() if post.posted_at else post.day


def match(rows: list[dict[str, Any]], posts: list[SocialPost]) -> dict[int, SocialPost]:
    """Row number -> its post: by the owner's link first, then by title and day. A post once."""
    found: dict[int, SocialPost] = {}
    used: set[uuid.UUID] = set()
    for number, row in enumerate(rows):
        link, key = _norm_link(row["link"]), _fold(row["id"])
        for post in posts:
            given = _norm_link(post.posted_link)
            if post.id in used or not given:
                continue
            if (link and link == given) or (len(key) >= 6 and key in _fold(post.posted_link)):
                found[number] = post
                used.add(post.id)
                break
    for number, row in enumerate(rows):
        if number in found or not row["title"] or row["day"] is None:
            continue
        title = _fold(row["title"])[:TITLE_LETTERS]
        for post in posts:
            if post.id in used:
                continue
            near = abs((_post_day(post) - row["day"]).days) <= DAYS_APART
            if near and title in _titles_of(post):
                found[number] = post
                used.add(post.id)
                break
    return found


def _post_kind(post: SocialPost) -> str:
    return "clip" if post.new_clip else str((post.material or {}).get("kind") or "video")


def read_export(company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]) -> dict:
    """The job ``social.read_export``: the numbers of each row into its post. No model."""
    try:
        sheet_id = uuid.UUID(str(settings["sheet_id"]))
    except (KeyError, ValueError) as error:
        raise JobFailed("The export to read is not known.") from error
    from app.services.company.companies import get_company, today_in

    today = today_in(get_company(company_id))
    with transaction():
        sheet = db.session.scalar(
            scoped(AnalysisSheet, company_id).where(AnalysisSheet.id == sheet_id).with_for_update()
        )
        marked = (sheet.attributes or {}).get(SHEET_KEY) if sheet is not None else None
        doc = exports().get(str((marked or {}).get("platform")))
        if sheet is None or doc is None:
            raise JobFailed(word("errors.not_an_export"))
        rows, totals = rows_of(sheet, doc)
        posts = list(
            db.session.scalars(
                scoped(SocialPost, company_id)
                .where(SocialPost.platform == doc.platform, SocialPost.state == "posted")
                .order_by(SocialPost.posted_at, SocialPost.seq)
                .with_for_update()
            )
        )
        matched = match(rows, posts)
        for number, post in matched.items():
            post.numbers = rows[number]["numbers"] | {
                "sheet_id": str(sheet.id),
                "read_on": today.isoformat(),
            }
        other = [
            {
                "day": row["day"].isoformat() if row["day"] else None,
                "kind": row["kind"],
                "numbers": row["numbers"],
            }
            for number, row in enumerate(rows)
            if number not in matched
        ]
        sheet.attributes = {
            **(sheet.attributes or {}),
            SHEET_KEY: {
                "platform": doc.platform,
                "rows": len(rows),
                "matched": len(matched),
                "totals": totals,
                "other": other,
            },
        }
        details = {
            "sheet_id": str(sheet.id),
            "platform": doc.platform,
            "rows": len(rows),
            "matched": len(matched),
            "other": len(other),
            "totals": totals,
        }
        audit(
            company_id,
            READ,
            actor=Actor.system(),
            target_type="analysis_sheet",
            target_id=sheet.id,
            details=details,
        )
        emit_event(company_id, READ, details)
    return details


def newest_exports(company_id: uuid.UUID) -> dict[str, AnalysisSheet]:
    """The newest export that was read, of each platform."""
    found: dict[str, AnalysisSheet] = {}
    for sheet in db.session.scalars(
        scoped(AnalysisSheet, company_id)
        .where(AnalysisSheet.state == "active")
        .order_by(AnalysisSheet.seq.desc())
    ):
        marked = (sheet.attributes or {}).get(SHEET_KEY) or {}
        platform = marked.get("platform")
        if platform and "rows" in marked and platform not in found:
            found[platform] = sheet
    return found


# --- What worked -------------------------------------------------------------------------------


@lru_cache(maxsize=1)
def worked_file() -> dict[str, Any]:
    return json.loads(catalog_file("social", "what_worked.json").read_text(encoding="utf-8"))


def _leader_of(company_id: uuid.UUID, task_id: uuid.UUID) -> uuid.UUID | None:
    task = db.session.scalar(scoped(Task, company_id).where(Task.id == task_id))
    if task is None:
        return None
    if task.parent_id is not None:
        parent = db.session.scalar(scoped(Task, company_id).where(Task.id == task.parent_id))
        if parent is not None and parent.assignee_id is not None:
            return parent.assignee_id
    return task.assignee_id


def what_worked(company_id: uuid.UUID, task_id: uuid.UUID, settings: Mapping[str, Any]) -> dict:
    """The job ``social.what_worked``: the fixed analyses, each kept as an answer by the post,
    and the newest line of each for Zoya's next plan. Code only: no model (D122)."""
    from app.services.company.companies import get_company, today_in
    from app.services.records.analysis import fixed_answer, keep_fixed

    wanted = worked_file()
    pack = db.session.scalar(
        scoped(CompanyPack, company_id).where(CompanyPack.pack_key == "social")
    )
    if pack is None:
        raise JobFailed("This company does not use the Posts page.")
    member_id = _leader_of(company_id, task_id)
    today = today_in(get_company(company_id)).isoformat()
    shown: list[dict[str, Any]] = []
    lines: dict[str, dict[str, Any]] = {}
    for each in wanted["analyses"]:
        if len(shown) >= wanted["most"]:
            break
        answer = fixed_answer(
            company_id, each["dataset"], each["function"], each["settings"], each["question"]
        )
        if answer is None or not answer.get("sentences"):
            continue
        kept = keep_fixed(
            company_id,
            task_id,
            member_id,
            answer,
            question=each["question"],
            details={"state": "answered", "function": answer["function"], "social": each["key"]},
        )
        text = " ".join(str(line) for line in answer["sentences"][:2])
        lines[each["key"]] = {
            "key": each["key"],
            "text": text,
            "result_id": str(kept.id),
            "on": today,
        }
        shown.append({"result_id": str(kept.id), "title": each["question"], "lines": text})
    with transaction():
        row = db.session.scalar(
            scoped(CompanyPack, company_id)
            .where(CompanyPack.id == pack.id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        before = {
            str(each.get("key")): each
            for each in (row.attributes or {}).get(WHAT_WORKED) or []
            if isinstance(each, dict)
        }
        merged = [
            lines.get(each["key"]) or before[each["key"]]
            for each in wanted["analyses"]
            if each["key"] in lines or each["key"] in before
        ]
        row.attributes = {**(row.attributes or {}), WHAT_WORKED: merged}
        details = {"answers": len(shown), "lines": len(lines)}
        audit(
            company_id,
            WORKED,
            actor=Actor.system(),
            target_type="company_pack",
            target_id=row.id,
            details=details,
        )
        emit_event(company_id, WORKED, details)
    return {"answers": shown, "lines": [each["text"] for each in lines.values()]}


def worked_lines(company_id: uuid.UUID) -> list[dict[str, Any]]:
    row = db.session.scalar(scoped(CompanyPack, company_id).where(CompanyPack.pack_key == "social"))
    return [
        dict(each)
        for each in ((row.attributes or {}).get(WHAT_WORKED) if row is not None else None) or []
        if isinstance(each, dict) and each.get("text")
    ]


def stats_headline(context: TaskContext, name: str) -> dict[str, Any]:
    part = context.parts.get("read")
    made = dict(part.result or {}) if part is not None else {}
    if not made:
        return {"headline": word("headlines.social_stats.stopped")}
    platform = platforms().get(str(made.get("platform")))
    worked = context.parts.get("worked")
    return {
        "headline": word(
            "headlines.social_stats.read",
            rows=made.get("rows", 0),
            platform=platform.name.en if platform else "",
            matched=made.get("matched", 0),
        ),
        **made,
        "answers": len(((worked.result or {}) if worked else {}).get("answers") or []),
    }


register_headline(WORKFLOW, stats_headline)


def numbers_page(company_id: uuid.UUID, language: str = "en") -> dict[str, Any]:
    """**Numbers**: the hints, the newest export read of each platform, and what worked with its
    kept answers (charts and tables of the Analyst's functions)."""
    from app.models.analysis import AnalysisResult

    known = platforms()
    found = []
    for platform, sheet in newest_exports(company_id).items():
        marked = (sheet.attributes or {}).get(SHEET_KEY) or {}
        found.append(
            {
                "platform": platform,
                "platform_name": said(known[platform].name.model_dump(), language)
                if platform in known
                else platform,
                "sheet_id": str(sheet.id),
                "name": sheet.name,
                "rows": int(marked.get("rows") or 0),
                "matched": int(marked.get("matched") or 0),
                "created_at": sheet.created_at.isoformat() if sheet.created_at else None,
            }
        )
    lines = worked_lines(company_id)
    ids = []
    for each in lines:
        try:
            ids.append(uuid.UUID(str(each.get("result_id"))))
        except ValueError:
            continue
    results = {
        row.id: row
        for row in db.session.scalars(
            scoped(AnalysisResult, company_id).where(AnalysisResult.id.in_(ids or [uuid.uuid4()]))
        )
    }
    answers = [
        {
            "result_id": str(row.id),
            "question": row.question,
            "chart": row.chart,
            "columns": row.table_columns,
            "rows": row.table_rows,
            "sentences": row.sentences,
        }
        for row in (results.get(each) for each in ids)
        if row is not None
    ]
    return {
        "hints": hints(language),
        "exports": found,
        "lines": [str(each["text"]) for each in lines],
        "answers": answers,
    }
