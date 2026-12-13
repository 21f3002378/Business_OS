"""Made-up records for a sample company that the owner described."""

from flask import Blueprint, g
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import ErrorOut, MadeUpOut, TaskOut
from app.api.spec import spec
from app.api.tasks import task_out
from app.core.history import Actor
from app.core.scope import company_access
from app.scenarios.made_up import ask_to_fill, can_fill

bp = Blueprint("made_up", __name__)
PATH = "/companies/<uuid:company_id>/made-up-records"
TAGS = ["Sample data"]


@bp.get(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=MadeUpOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut), tags=TAGS)
def made_up_records(company_id):
    """Whether this company is an empty sample that can be filled."""
    return MadeUpOut(possible=can_fill(g.company_id))


@bp.post(PATH)
@auth_required()
@company_access(role="owner")
@spec.validate(
    resp=Response(
        HTTP_200=TaskOut, HTTP_201=TaskOut, HTTP_403=ErrorOut, HTTP_404=ErrorOut, HTTP_409=ErrorOut
    ),
    tags=TAGS,
)
def fill_with_made_up_records(company_id):
    """The worker writes them, and then everybody starts to work. Twice gives one task (200)."""
    task, is_new = ask_to_fill(g.company_id, actor=Actor.for_user(current_user))
    return task_out(task), 201 if is_new else 200
