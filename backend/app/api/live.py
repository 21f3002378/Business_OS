"""What is going on now, and the stream that says when to look again."""

import uuid

from flask import Blueprint, current_app, g
from flask import Response as RawResponse
from flask_security import auth_required, current_user
from redis import RedisError
from spectree import Response
from sqlalchemy import select

from app.api.hiding import is_hidden
from app.api.schemas import (
    ErrorOut,
    HandoverOut,
    LastWorkOut,
    LiveOut,
    MemberNowOut,
    NextWorkOut,
    PersonNowOut,
    ProcessOut,
    ProcessStepOut,
    RecentHandoverOut,
    RoomNumberOut,
    WorkedTogetherOut,
)
from app.api.spec import spec
from app.core.errors import AppError
from app.core.live import Stream
from app.core.scope import company_access
from app.engine.recipes import event_words
from app.extensions import db
from app.models.auth import User
from app.models.company import Company, Membership
from app.services.work.live_status import LastWork, MemberNow, Process, live_status, people_now

bp = Blueprint("live", __name__)
TAGS = ["Live"]


def _last(last: LastWork | None) -> LastWorkOut | None:
    if last is None:
        return None
    task = last.task
    return LastWorkOut(
        task_id=task.id,
        title=task.title,
        headline=None if is_hidden(task) else (task.result or {}).get("headline"),
        finished_at=last.finished_at,
    )


def _member(now: MemberNow, *, is_owner: bool = True) -> MemberNowOut:
    # Staff are not the "you" whose yes is waited for (review 3)
    state = "waits_for_owner" if not is_owner and now.state == "waits_for_you" else now.state
    return MemberNowOut(
        last=_last(now.last),
        next=NextWorkOut.model_validate(now.next) if now.next else None,
        member_id=now.member_id,
        state=state,
        task_id=now.task.id if now.task else None,
        title=now.task.title if now.task else None,
        given_by_id=now.given_by_id,
        waits_for_ids=now.waits_for_ids,
        more=now.more,
    )


def _process(process: Process) -> ProcessOut:
    task = process.task
    return ProcessOut(
        task_id=task.id,
        name=process.name,
        because=task.input.get("because"),
        leader_id=task.assignee_id,
        status=task.status,
        started_at=task.created_at,
        steps=[
            ProcessStepOut(
                task_id=step.id,
                title=step.title,
                member_id=step.assignee_id,
                status=step.status,
                kind=step.part_kind,
                wait_event=event_words(step.wait_event) if step.wait_event else None,
                remind_on=step.remind_on,
                default_on=step.default_on,
            )
            for step in process.steps
        ],
    )


@bp.get("/companies/<uuid:company_id>/org/live")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=LiveOut, HTTP_404=ErrorOut), tags=TAGS)
def live(company_id):
    """What each AI employee does now, who asked whom, and the processes that are running.

    Staff read it too: no amounts, no numbers of the rooms, and no results or reasons that could
    name one (D29).
    """
    is_owner = g.company_role == "owner"
    now = live_status(g.company_id, with_money=is_owner)
    return LiveOut(
        members=[_member(member, is_owner=is_owner) for member in now.members],
        handovers=[
            HandoverOut(
                task_id=each.task.id,
                title=each.task.title,
                from_id=each.from_id,
                to_id=each.to_id,
                status=each.task.status,
            )
            for each in now.handovers
        ],
        processes=[_process(process) for process in now.processes],
        # The numbers of the business (unpaid invoices, open enquiries) are the owner's (review 3)
        rooms=[RoomNumberOut.model_validate(room) for room in now.rooms] if is_owner else [],
        worked_together=[WorkedTogetherOut.model_validate(pair) for pair in now.worked_together],
        people=[
            PersonNowOut(member_id=who, to_do=todo, handed_in=handed)
            for who, todo, handed in people_now(g.company_id)
        ],
        recent=[
            RecentHandoverOut(
                task_id=each.task.id,
                title=each.task.title,
                from_id=each.from_id,
                to_id=each.to_id,
                at=each.at,
                what=each.what,
            )
            for each in now.recent
        ],
    )


@bp.get("/companies/<uuid:company_id>/stream")
@auth_required()
@company_access(role="staff")
def stream(company_id):
    """Server-Sent Events: ``changed`` after each saved change, ``ping`` while it is quiet.

    Says only what kind of thing changed. The first message always comes, so a page that was
    away looks again. Not in the API document: SpecTree reads an answer to its end before it
    sends it, and this one has none.
    """
    app, company, user = current_app._get_current_object(), g.company_id, current_user.id

    def may_still_look() -> bool:
        with app.app_context():
            return _may_look(company, user)

    try:
        events = Stream(company, user, may_still_look)
    except RedisError as error:
        raise AppError(
            "Live updates are not available right now.", code="no_live_updates", status=503
        ) from error
    response = RawResponse(iter(events), mimetype="text/event-stream")
    # Also when the browser leaves before the first message is read
    response.call_on_close(events.close)
    response.headers["Cache-Control"] = "no-store"
    # A proxy in between must not collect the messages
    response.headers["X-Accel-Buffering"] = "no"
    return response


def _may_look(company_id: uuid.UUID, user_id: int) -> bool:
    query = (
        select(Membership.id)
        .join(User, User.id == Membership.user_id)
        .join(Company, Company.id == Membership.company_id)
        .where(Membership.company_id == company_id, Membership.user_id == user_id)
        .where(User.active, Company.archived_at.is_(None))
    )
    return db.session.scalar(query) is not None
