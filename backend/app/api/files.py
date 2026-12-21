"""The files of a company, for its owner (sprint 28)."""

import base64
import binascii
import uuid
from datetime import datetime
from urllib.parse import quote

from flask import Blueprint, g, request
from flask import Response as RawResponse
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import ValidationFailedError
from app.core.history import Actor
from app.core.scope import company_access
from app.services.records import files

bp = Blueprint("files", __name__)
TAGS = ["Files"]
BASE = "/companies/<uuid:company_id>/files"
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


class FileOut(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    size: int
    department_key: str | None
    ai_may_read: bool
    created_at: datetime


class FilesOut(BaseModel):
    files: list[FileOut]


class AddIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=300)
    content_base64: str = Field(max_length=files.MOST_BYTES * 4 // 3 + 8)
    department_key: str | None = None


class ChangeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ai_may_read: bool | None = None
    department_key: str | None = None


class DoneOut(BaseModel):
    ok: bool = True


def _actor() -> Actor:
    return Actor.for_user(current_user)


def _out(found) -> FileOut:
    return FileOut.model_validate(found, from_attributes=True)


@bp.get(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=FilesOut, **_ERRORS), tags=TAGS)
def index(company_id):
    """The files of the company, oldest first."""
    return FilesOut(files=[_out(each) for each in files.all_files(g.company_id)])


@bp.post(BASE)
@auth_required()
@company_access(role="owner")
@spec.validate(json=AddIn, resp=Response(HTTP_201=FileOut, **_ERRORS), tags=TAGS)
def add(company_id):
    """Keep a file. The AI may not read it until the owner switches that on."""
    body: AddIn = request.context.json
    try:
        content = base64.b64decode(body.content_base64, validate=True)
    except binascii.Error:
        raise ValidationFailedError("The file did not arrive whole. Try again.") from None
    found = files.add(
        g.company_id, body.name, content, department_key=body.department_key, actor=_actor()
    )
    return _out(found), 201


@bp.patch(f"{BASE}/<uuid:file_id>")
@auth_required()
@company_access(role="owner")
@spec.validate(json=ChangeIn, resp=Response(HTTP_200=FileOut, **_ERRORS), tags=TAGS)
def change(company_id, file_id):
    """Whether the AI may read the file, and which department it belongs to."""
    body: ChangeIn = request.context.json
    found = files.change(
        g.company_id,
        file_id,
        actor=_actor(),
        ai_may_read=body.ai_may_read,
        department_key=body.department_key,
        set_department="department_key" in body.model_fields_set,
    )
    return _out(found)


@bp.get(f"{BASE}/<uuid:file_id>/download")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def download(company_id, file_id):
    """The file as it was uploaded. Always a download, never shown as a page."""
    found = files.get_file(g.company_id, file_id)
    answer = RawResponse(found.content, mimetype=files.MIME[found.kind])
    plain = found.name.encode("ascii", "ignore").decode() or f"file.{found.kind}"
    answer.headers["Content-Disposition"] = (
        f"attachment; filename=\"{plain}\"; filename*=UTF-8''{quote(found.name)}"
    )
    answer.headers["X-Content-Type-Options"] = "nosniff"
    return answer


@bp.delete(f"{BASE}/<uuid:file_id>")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=DoneOut, **_ERRORS), tags=TAGS)
def remove(company_id, file_id):
    """Really delete the file and the text taken out of it (D145)."""
    files.remove(g.company_id, file_id, actor=_actor())
    return DoneOut()
