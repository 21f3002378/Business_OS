"""Bringing in goods, stock, sellers and prices, and taking an import back (S15-06)."""

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import (
    ErrorOut,
    GoodsImportOut,
    GoodsLineOut,
    ImportBatchListOut,
    ImportBatchOut,
    ImportColumnOut,
    ImportIn,
    ImportProblemOut,
)
from app.api.spec import spec
from app.core.history import Actor
from app.core.scope import company_access
from app.engine.packs import pack_required
from app.packs.inventory import bring_in as import_goods
from app.services.company.companies import get_company

bp = Blueprint("bring_in", __name__)
BASE = "/companies/<uuid:company_id>/import"
TAGS = ["Import"]
_ERRORS = {"HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut}


KINDS = "<any(goods,stock,sellers,prices):kind>"


def _goods_out(look: import_goods.GoodsLook, batch=None) -> GoodsImportOut:
    return GoodsImportOut(
        kind=look.kind,
        currency=get_company(g.company_id).currency,
        columns=[
            ImportColumnOut(written=each.written, label=import_goods.LABELS.get(each.meaning))
            for each in look.columns
        ],
        lines=[GoodsLineOut.model_validate(line) for line in look.lines],
        problems=[ImportProblemOut.model_validate(each) for each in look.problems],
        new=len(look.new),
        batch=ImportBatchOut.model_validate(batch) if batch else None,
    )


@bp.post(f"{BASE}/{KINDS}/look")
@auth_required()
@company_access(role="owner")
@pack_required("inventory")
@spec.validate(json=ImportIn, resp=Response(HTTP_200=GoodsImportOut, **_ERRORS), tags=TAGS)
def look_goods(company_id, kind):
    """What the app understands of a table of goods, stock, sellers or prices. Saves nothing."""
    body: ImportIn = request.context.json
    return _goods_out(import_goods.look_at(g.company_id, kind, body.text))


@bp.post(f"{BASE}/{KINDS}")
@auth_required()
@company_access(role="owner")
@pack_required("inventory")
@spec.validate(json=ImportIn, resp=Response(HTTP_200=GoodsImportOut, **_ERRORS), tags=TAGS)
def save_goods(company_id, kind):
    """Save all of it, or nothing. The same table again adds nothing."""
    body: ImportIn = request.context.json
    actor = Actor.for_user(current_user)
    look, batch = import_goods.save(g.company_id, kind, body.text, actor=actor)
    return _goods_out(look, batch)


@bp.get(f"{BASE}s")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=ImportBatchListOut, HTTP_404=ErrorOut), tags=TAGS)
def list_batches(company_id):
    """The last imports of goods, stock, sellers and prices, with what can be undone."""
    found = import_goods.batches(g.company_id)
    return ImportBatchListOut(batches=[ImportBatchOut.model_validate(each) for each in found])


@bp.post(f"{BASE}/<uuid:batch_id>/undo")
@auth_required()
@company_access(role="owner")
@spec.validate(resp=Response(HTTP_200=ImportBatchOut, **_ERRORS), tags=TAGS)
def undo_import(company_id, batch_id):
    """Take an import back if nothing was used or changed after it. Twice is fine."""
    batch = import_goods.undo(g.company_id, batch_id, actor=Actor.for_user(current_user))
    return ImportBatchOut.model_validate(batch)
