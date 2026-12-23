"""A company's own forms (S31-01). A file of ``catalog/forms`` is copied once for the company, under
a key like "order"; the owner changes the copy, and each change is a new version.

What an ability reads into is always the company's newest version, and an order keeps the
version it was read with."""

from __future__ import annotations

import re
import uuid
from typing import Any

from pydantic import ValidationError

from app.core.errors import NotFoundError, ValidationFailedError
from app.core.history import Actor, audit, emit_event
from app.core.scope import scoped
from app.core.transaction import transaction
from app.engine.abilities.forms import MOST_FIELDS, Form, FormField, all_forms, get_form
from app.extensions import db
from app.models.company import Company, CompanyPlan
from app.models.forms import CompanyForm
from app.services.records.list_check import is_secret

# The keys a company has its own copy under; a file of the same key is the fallback
ORDER = "order"
COMPANY_KEYS = (ORDER,)
FALLBACK = "order_general"
LONGEST_LABEL = 80


def form_row(company_id: uuid.UUID, key: str) -> CompanyForm | None:
    return db.session.scalar(
        scoped(CompanyForm, company_id)
        .where(CompanyForm.key == key)
        .order_by(CompanyForm.version.desc())
        .limit(1)
    )


def form_for(company_id: uuid.UUID, key: str) -> Form | None:
    """The company's newest version of the form, else the file of that key, else None."""
    row = form_row(company_id, key)
    if row is None:
        return get_form(key)
    based = get_form(row.based_on) if row.based_on else None
    return Form(
        key=key,
        title=row.title,
        about=based.about if based else row.title,
        words=based.words if based else "",
        version=row.version,
        fields=tuple(FormField.model_validate(each) for each in row.fields),
        sections=based.sections if based else (),
    )


def choose_file(text: str, lines: set[str]) -> str:
    """The file that fits a company, by the words of its description: the most words of a file
    in the text win; none: the general order form."""
    seen = set(re.findall(r"[^\W_]+", text.casefold()))
    best, score = FALLBACK, 0
    for file in all_forms().values():
        if not file.key.startswith("order_") or file.key == FALLBACK:
            continue
        found = sum(1 for word in file.words.split() if word in seen)
        if found > score:
            best, score = file.key, found
    return best


def ensure_order_form(
    company: Company, *, actor: Actor, data_origin: str, file_key: str | None = None
) -> CompanyForm | None:
    """The first copy, when the company has none yet. Done when a post that reads orders gets
    its holder; a sample made from a file names its form (``file_key``)."""
    with transaction():
        if form_row(company.id, ORDER) is not None:
            return None
        description = db.session.scalar(
            scoped(CompanyPlan, company.id).with_only_columns(CompanyPlan.description)
        )
        lines = {line["key"] for line in (company.settings.get("business") or {}).get("lines", [])}
        chosen = file_key or choose_file(description or "", lines)
        return _copy(company.id, ORDER, chosen, 1, actor, data_origin)


def _copy(
    company_id: uuid.UUID, key: str, file_key: str, version: int, actor: Actor, data_origin: str
) -> CompanyForm:
    file = all_forms()[file_key]
    row = CompanyForm(
        id=uuid.uuid4(),
        company_id=company_id,
        key=key,
        title=file.title,
        version=version,
        fields=[each.model_dump(mode="json", exclude_none=True) for each in file.fields],
        based_on=file_key,
        data_origin=data_origin,
    )
    db.session.add(row)
    db.session.flush()
    audit(
        company_id,
        "form.changed",
        actor=actor,
        target_type="form",
        target_id=row.id,
        details={"key": key, "version": version, "based_on": file_key},
    )
    return row


def ensure_for_spec(company: Company, spec: Any, *, data_origin: str) -> None:
    """A job that reads into a company form brings the first copy of it."""
    for work in spec.task_types:
        form = (work.settings or {}).get("form") if work.key.startswith("ab.") else None
        if form == ORDER:
            ensure_order_form(company, actor=Actor.system(), data_origin=data_origin)


def change_form(
    company_id: uuid.UUID,
    key: str,
    *,
    fields: list[dict[str, Any]] | None = None,
    use_file: str | None = None,
    actor: Actor,
) -> CompanyForm:
    """The owner's change, as the next version: other fields, or another file as the base."""
    with transaction():
        row = form_row(company_id, key)
        if row is None:
            raise NotFoundError("This company has no such form.", code="form_not_found")
        data_origin = row.data_origin
        if use_file is not None:
            if use_file not in all_forms() or not use_file.startswith("order_"):
                raise ValidationFailedError("There is no such order form to start from.")
            return _copy(company_id, key, use_file, row.version + 1, actor, data_origin)
        checked = _checked(fields or [], row.based_on)
        new = CompanyForm(
            id=uuid.uuid4(),
            company_id=company_id,
            key=key,
            title=row.title,
            version=row.version + 1,
            fields=checked,
            based_on=row.based_on,
            data_origin=data_origin,
        )
        db.session.add(new)
        db.session.flush()
        audit(
            company_id,
            "form.changed",
            actor=actor,
            target_type="form",
            target_id=new.id,
            details={"key": key, "version": new.version},
        )
        return new


def _checked(fields: list[dict[str, Any]], based_on: str | None = None) -> list[dict[str, Any]]:
    if not 1 <= len(fields) <= MOST_FIELDS:
        raise ValidationFailedError(f"A form has 1 to {MOST_FIELDS} details.")
    found = []
    for number, each in enumerate(fields, 1):
        try:
            field = FormField.model_validate(each)
        except ValidationError as error:
            raise ValidationFailedError(
                f"Detail {number}: {error.errors()[0]['msg']}",
                fields=[{"field": f"fields.{number - 1}", "message": error.errors()[0]["msg"]}],
            ) from error
        for words in (field.label, field.hint or ""):
            if len(words) > LONGEST_LABEL * 2 or is_secret(words):
                raise ValidationFailedError(
                    f"Detail {number}: a form asks for no passwords, card or account numbers.",
                    fields=[{"field": f"fields.{number - 1}", "message": "Not allowed."}],
                )
        found.append(field.model_dump(mode="json", exclude_none=True))
    keys = [each["key"] for each in found]
    if len(set(keys)) != len(keys):
        raise ValidationFailedError("A detail is there twice.")
    # The rules of showing (S38-03) must name real details, with no circle
    based = get_form(based_on) if based_on else None
    try:
        Form(
            key="copy",
            title="copy",
            about="copy",
            words="",
            fields=tuple(FormField.model_validate(each) for each in found),
            sections=based.sections if based else (),
        )
    except ValidationError as error:
        raise ValidationFailedError(
            error.errors()[0]["msg"].removeprefix("Value error, ")
        ) from error
    return found


def as_page(company_id: uuid.UUID, key: str) -> dict[str, Any]:
    form = form_for(company_id, key)
    if form is None:
        raise NotFoundError("This company has no such form.", code="form_not_found")
    return {
        "key": key,
        "title": form.title,
        "version": form.version,
        "fields": [each.model_dump(mode="json", exclude_none=True) for each in form.fields],
        "sections": [each.model_dump(mode="json", exclude_none=True) for each in form.sections],
        "files": [
            {"key": file.key, "title": file.title}
            for file in all_forms().values()
            if file.key.startswith("order_")
        ],
    }


def back_to(company_id: uuid.UUID, key: str, version: int, *, actor: Actor) -> dict[str, Any]:
    """**Go back to version N** of a form (S47-05, D303): a new version with N's fields, title and
    base. Orders keep the version they were read with. Returns {kind, key, from, to, new}."""
    with transaction():
        row = form_row(company_id, key)
        if row is None:
            raise NotFoundError("This company has no such form.", code="form_not_found")
        if version == row.version:
            raise ValidationFailedError("This is the version in use.", code="version_in_use")
        old = db.session.scalar(
            scoped(CompanyForm, company_id).where(
                CompanyForm.key == key, CompanyForm.version == version
            )
        )
        if old is None:
            raise NotFoundError("There is no such version.", code="version_not_found")
        new = CompanyForm(
            id=uuid.uuid4(),
            company_id=company_id,
            key=key,
            title=old.title,
            version=row.version + 1,
            fields=list(old.fields),
            based_on=old.based_on,
            data_origin=row.data_origin,
        )
        db.session.add(new)
        db.session.flush()
        details = {"kind": "form", "key": key, "from": row.version, "to": version}
        details["new"] = new.version
        audit(
            company_id,
            "definition.went_back",
            actor=actor,
            target_type="form",
            target_id=new.id,
            details=details,
        )
        emit_event(company_id, "definition.went_back", details)
        return details
