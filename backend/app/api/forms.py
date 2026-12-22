"""The company's own order form: read it, change it, start again from another file (S31-01)."""

import uuid
from typing import Any

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import NotFoundError
from app.core.history import Actor
from app.core.scope import company_access
from app.services.records import forms

bp = Blueprint("forms", __name__)
TAGS = ["Order form"]
PATH = "/companies/<uuid:company_id>/forms/<string:key>"


class FormFieldIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(max_length=40)
    label: str = Field(max_length=200)
    kind: str
    required: bool = False
    options: list[str] = []
    hint: str | None = Field(default=None, max_length=200)
    # When the detail shows (S38-03): {"field": ..., "in": [...]} or {"field": ..., "is_set": true}
    section: str | None = Field(default=None, max_length=40)
    show_when: dict[str, Any] | None = None
    required_when: dict[str, Any] | None = None


class FormIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Either the new list of details, or a file to start again from
    fields: list[FormFieldIn] | None = None
    use_file: str | None = Field(default=None, max_length=40)


class FormOut(BaseModel):
    key: str
    title: str
    version: int
    fields: list[dict[str, Any]]
    sections: list[dict[str, Any]] = []
    files: list[dict[str, str]] = Field(description="Order forms that it can start from")


def _check_key(key: str) -> None:
    if key not in forms.COMPANY_KEYS:
        raise NotFoundError("This company has no such form.", code="form_not_found")


@bp.get(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=FormOut, HTTP_404=ErrorOut), tags=TAGS)
def get_form(company_id: uuid.UUID, key: str):
    """The newest version of the form."""
    _check_key(key)
    return forms.as_page(g.company_id, key)


@bp.put(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=FormIn, resp=Response(HTTP_200=FormOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut), tags=TAGS
)
def put_form(company_id: uuid.UUID, key: str):
    """Change the form. Each change is the next version."""
    _check_key(key)
    body: FormIn = request.context.json
    forms.change_form(
        g.company_id,
        key,
        fields=[each.model_dump(exclude_none=True) for each in body.fields]
        if body.fields is not None
        else None,
        use_file=body.use_file,
        actor=Actor.for_user(current_user),
    )
    return forms.as_page(g.company_id, key)
