"""The notice on the phone: key, switch on, switch off (S15-07)."""

from flask import Blueprint, request
from flask_security import auth_required, current_user
from pydantic import BaseModel, ConfigDict, Field
from spectree import Response

from app.api.schemas import ErrorOut
from app.api.spec import spec
from app.core.errors import NotFoundError
from app.services.talk import notices

bp = Blueprint("push", __name__)
TAGS = ["Notices"]


class PushStateOut(BaseModel):
    available: bool = Field(description="The server has its keys; false until Mohit pastes them")
    public_key: str | None
    on: bool


class OffIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    endpoint: str | None = Field(default=None, max_length=2000)


def _state() -> PushStateOut:
    return PushStateOut(
        available=notices.configured(),
        public_key=notices.public_key(),
        on=notices.is_on(current_user.id),
    )


@bp.get("/push")
@auth_required()
@spec.validate(resp=Response(HTTP_200=PushStateOut), tags=TAGS)
def state():
    """Whether notices can be switched on, and whether this login has switched them on."""
    return _state()


@bp.post("/push/on")
@auth_required()
@spec.validate(
    json=notices.SubscriptionIn,
    resp=Response(HTTP_200=PushStateOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut),
    tags=TAGS,
)
def switch_on():
    """Save this phone or browser for notices."""
    if not notices.configured():
        raise NotFoundError("Notices are not switched on for this app yet.", code="push_off")
    notices.subscribe(current_user.id, request.context.json)
    return _state()


@bp.post("/push/off")
@auth_required()
@spec.validate(json=OffIn, resp=Response(HTTP_200=PushStateOut, HTTP_422=ErrorOut), tags=TAGS)
def switch_off():
    """Stop the notices for this phone, or for all phones of this login."""
    body: OffIn = request.context.json
    notices.unsubscribe(current_user.id, body.endpoint)
    return _state()
