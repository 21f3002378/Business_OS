"""The talk about a piece of work, read from the saved work. Nothing can be written here."""

from flask import Blueprint, g, request
from flask_security import auth_required
from spectree import Response

from app.api.schemas import (
    ConversationItemOut,
    ConversationListIn,
    ConversationListOut,
    ConversationOut,
    ErrorOut,
    LineOut,
)
from app.api.spec import spec
from app.core.scope import company_access
from app.services.talk import conversations
from app.services.talk.conversations import Conversation

bp = Blueprint("conversations", __name__)
BASE = "/companies/<uuid:company_id>"
TAGS = ["Conversations"]


def _head(found: Conversation) -> dict:
    return {
        "task_id": found.task.id,
        "title": found.task.title,
        "status": found.task.status,
        "started_at": found.task.created_at,
        "member_ids": found.member_ids,
    }


@bp.get(f"{BASE}/conversations")
@auth_required()
@company_access(role="staff")
@spec.validate(
    query=ConversationListIn,
    resp=Response(HTTP_200=ConversationListOut, HTTP_404=ErrorOut),
    tags=TAGS,
)
def list_conversations(company_id):
    """Newest first: all, or those of one employee or one room."""
    query: ConversationListIn = request.context.query
    page = conversations.list_conversations(
        g.company_id,
        with_money=g.company_role == "owner",
        member_id=query.member_id,
        department_id=query.department_id,
        cursor=query.cursor,
        limit=query.limit,
    )
    return ConversationListOut(
        conversations=[
            ConversationItemOut(**_head(found), last_line=LineOut.model_validate(found.lines[-1]))
            for found in page.items
        ],
        next_cursor=page.next_cursor,
    )


@bp.get(f"{BASE}/tasks/<uuid:task_id>/conversation")
@auth_required()
@company_access(role="staff")
@spec.validate(resp=Response(HTTP_200=ConversationOut, HTTP_404=ErrorOut), tags=TAGS)
def get_conversation(company_id, task_id):
    """Who asked whom, what they answered and what the owner said, in order."""
    found = conversations.conversation(g.company_id, task_id, with_money=g.company_role == "owner")
    return ConversationOut(
        **_head(found), lines=[LineOut.model_validate(line) for line in found.lines]
    )
