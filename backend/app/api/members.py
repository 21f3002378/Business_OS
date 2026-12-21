"""One employee: what it does, may use and when it works, and how long it stays."""

import uuid
from dataclasses import asdict
from datetime import datetime

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from pydantic import BaseModel
from spectree import Response

from app.api.hiding import is_hidden
from app.api.schemas import (
    ErrorOut,
    EvidenceOut,
    JobCardIn,
    JobCardOut,
    LevelChoiceOut,
    LevelIn,
    MemberStepIn,
    PerformanceOut,
    ProfileOut,
    RequestOut,
    SupervisionOut,
    TrustIn,
    TrustOut,
    WorkOut,
    WorkTimeOut,
)
from app.api.spec import spec
from app.core.errors import ForbiddenError, NotFoundError
from app.core.history import Actor
from app.core.scope import company_access, scoped
from app.extensions import db
from app.models.org import Department, Member
from app.services.accounts.profile import Profile, get_profile
from app.services.company.companies import get_company
from app.services.company.employees import evidence, performance, possible_steps, take_step
from app.services.talk import desk
from app.services.work import job_card, model_level, use
from app.services.work.asking import contacts, requests_to
from app.services.work.trust import change_trust, trust_in

bp = Blueprint("members", __name__)
PATH = "/companies/<uuid:company_id>/members/<uuid:member_id>"
TAGS = ["Organization"]


@bp.get(PATH)
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=ProfileOut, HTTP_404=ErrorOut), tags=TAGS)
def member_profile(company_id, member_id):
    """The employee's job description, in the words the owner reads."""
    return _out(g.company_id, member_id)


class DeskLineOut(BaseModel):
    at: datetime
    kind: str
    who: str
    text: str
    task_id: uuid.UUID


class DeskUseOut(BaseModel):
    calls: int
    tokens: int
    credits: int
    credits_on: bool


class DeskOut(BaseModel):
    member_id: uuid.UUID
    name: str
    title: str
    kind: str
    status: str
    owner_contact: bool
    department: str | None
    boss: str | None
    up: list[DeskLineOut]
    down: list[DeskLineOut]
    # This month. Owner only
    use: DeskUseOut | None


@bp.get(f"{PATH}/desk")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=DeskOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def member_desk(company_id, member_id):
    """One employee's desk. Staff get their own and those below them, without amounts."""
    member = db.session.scalar(scoped(Member, g.company_id).where(Member.id == member_id))
    if member is None:
        raise NotFoundError("We could not find that employee.", code="member_not_found")
    if not desk.may_open(g.company_id, current_user.id, g.company_role, member):
        raise ForbiddenError("This desk is not yours to open.", code="desk_not_yours")
    owner = g.company_role == "owner"
    department = member.department_id and db.session.get(Department, member.department_id)
    boss = member.reports_to_id and db.session.get(Member, member.reports_to_id)
    spent = None
    if owner:
        found = use.company_use(g.company_id)
        row = next((r for r in found["by_member"] if r["member_id"] == member.id), {})
        spent = DeskUseOut(
            calls=row.get("calls", 0),
            tokens=row.get("tokens", 0),
            credits=row.get("credits", 0),
            credits_on=found["credits_on"],
        )

    def lines(found: list[desk.Line]) -> list[DeskLineOut]:
        return [DeskLineOut(**asdict(line)) for line in found]

    return DeskOut(
        member_id=member.id,
        name=member.display_name,
        title=member.title,
        kind=member.kind,
        status=member.status,
        owner_contact=member.owner_contact or member.reports_to_id is None,
        department=department.name if department else None,
        boss=boss.display_name if boss else None,
        up=lines(desk.up(g.company_id, member, hidden=is_hidden, with_requests=owner)),
        down=lines(desk.down(g.company_id, member, hidden=is_hidden)),
        use=spent,
    )


@bp.post(f"{PATH}/step")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=MemberStepIn,
    resp=Response(HTTP_200=ProfileOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut),
    tags=TAGS,
)
def step(company_id, member_id):
    """End the probation, pause, go on, or let go. Work that is done stays in the records."""
    body: MemberStepIn = request.context.json
    take_step(g.company_id, member_id, body.step, actor=Actor.for_user(current_user))
    return _out(g.company_id, member_id)


@bp.post(f"{PATH}/trust")
@auth_required()
@company_access(role="owner")
@spec.validate(
    json=TrustIn,
    resp=Response(
        HTTP_200=ProfileOut,
        HTTP_403=ErrorOut,
        HTTP_404=ErrorOut,
        HTTP_409=ErrorOut,
        HTTP_422=ErrorOut,
    ),
    tags=TAGS,
)
def trust(company_id, member_id):
    """More freedom in one kind of work, one step at a time, or less, to any step."""
    body: TrustIn = request.context.json
    change_trust(g.company_id, member_id, **body.model_dump(), actor=Actor.for_user(current_user))
    return _out(g.company_id, member_id)


def _out(company_id: uuid.UUID, member_id: uuid.UUID) -> ProfileOut:
    profile = get_profile(company_id, member_id)
    return ProfileOut(
        member_id=profile.member.id,
        status=profile.member.status,
        can_work=profile.can_work,
        mission=profile.mission,
        responsibilities=profile.responsibilities,
        out_of_scope=profile.out_of_scope,
        may_use=profile.may_use,
        work=[WorkOut.model_validate(work) for work in profile.work],
        contact_id=contacts(company_id)[profile.member.id].id,
        requests=[
            RequestOut(
                key=request.work.key, button=request.work.button, done_by_id=request.done_by.id
            )
            for request in requests_to(profile.member)
        ],
        works_when=[WorkTimeOut.model_validate(when) for when in profile.works_when],
        supervision=_supervision(profile) if g.company_role == "owner" else None,
    )


def _supervision(profile: Profile) -> SupervisionOut | None:
    if not profile.can_work:
        return None
    probation = profile.probation or {}
    return SupervisionOut(
        evidence=EvidenceOut.model_validate(evidence(profile.member)),
        steps=possible_steps(profile.member),
        started_on=probation.get("started_on"),
        ended_on=probation.get("ended_on"),
        currency=get_company(profile.member.company_id).currency,
        trust=[TrustOut.model_validate(each) for each in trust_in(profile.member)],
        performance=PerformanceOut.model_validate(performance(profile.member)),
    )


_CARD = Response(HTTP_200=JobCardOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut)


@bp.get(f"{PATH}/job-card")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=_CARD, tags=TAGS)
def get_job_card(company_id, member_id):
    """The job card in words the owner can change."""
    return JobCardOut.model_validate(job_card.card_of(g.company_id, member_id))


@bp.put(f"{PATH}/job-card")
@auth_required()
@company_access(role="owner")
@spec.validate(json=JobCardIn, resp=_CARD, tags=TAGS)
def change_job_card(company_id, member_id):
    """A new version of the job description. The one before is kept."""
    body: JobCardIn = request.context.json
    card = job_card.change_card(
        g.company_id, member_id, **body.model_dump(), actor=Actor.for_user(current_user)
    )
    return JobCardOut.model_validate(card)


@bp.post(f"{PATH}/job-card/undo")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=_CARD, tags=TAGS)
def undo_job_card(company_id, member_id):
    """Take the last change of the owner back."""
    card = job_card.undo(g.company_id, member_id, actor=Actor.for_user(current_user))
    return JobCardOut.model_validate(card)


@bp.post(f"{PATH}/job-card/default")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=_CARD, tags=TAGS)
def default_job_card(company_id, member_id):
    """Back to the first job of this kind of employee."""
    card = job_card.back_to_default(g.company_id, member_id, actor=Actor.for_user(current_user))
    return JobCardOut.model_validate(card)


_LEVEL = Response(HTTP_200=LevelChoiceOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_422=ErrorOut)


@bp.get(f"{PATH}/model-level")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=_LEVEL, tags=TAGS)
def get_model_level(company_id, member_id):
    """How strong the AI of this employee is, and what each level costs."""
    return LevelChoiceOut.model_validate(model_level.choice_of(g.company_id, member_id))


@bp.put(f"{PATH}/model-level")
@auth_required()
@company_access(role="owner")
@spec.validate(json=LevelIn, resp=_LEVEL, tags=TAGS)
def put_model_level(company_id, member_id):
    """Choose a level, or none for the normal one."""
    body: LevelIn = request.context.json
    choice = model_level.set_level(
        g.company_id, member_id, body.level, actor=Actor.for_user(current_user)
    )
    return LevelChoiceOut.model_validate(choice)
