"""POST /api/v1/report: an owner tells us about a problem (S15-09)."""

from flask import Blueprint, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.services.accounts import error_log

bp = Blueprint("report", __name__)


class ReportIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    page: str = Field(max_length=200, description="Where the owner was, for example /work")
    words: str = Field(max_length=2000, description="What went wrong, in the owner's own words")


class ReportOut(BaseModel):
    sent: bool


@bp.post("/report")
@auth_required()
@spec.validate(
    json=ReportIn,
    resp=Response(HTTP_200=ReportOut, HTTP_422=ErrorOut, HTTP_429=ErrorOut),
    tags=["System"],
)
def report():
    """Page, time, browser and the words arrive in the list of the control room. No records."""
    body: ReportIn = request.context.json
    error_log.report(
        current_user.id,
        page=body.page,
        browser=request.headers.get("User-Agent"),
        words=body.words,
    )
    return ReportOut(sent=True)
