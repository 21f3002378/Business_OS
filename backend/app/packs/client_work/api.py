"""API of the client work pack. All of it is for the owner: every answer tells prices (D29)."""

import uuid
from typing import Any

from flask import Blueprint, g, request
from flask_security import auth_required, current_user
from spectree import Response

from app.api.schemas import ErrorOut, PageIn
from app.api.spec import spec
from app.core.errors import NotFoundError, ValidationFailedError
from app.core.history import Actor
from app.core.quantities import line_total_minor, plain
from app.core.scope import company_access
from app.engine import workflows
from app.engine.data_rule import ai_may_read
from app.engine.packs import pack_required
from app.models.company import Company
from app.models.contact import Contact
from app.packs.client_work import (
    between_teams,
    following_up,
    jobs,
    orders,
    pieces,
    prices,
    repeating,
)
from app.packs.client_work import enquiries as enquiries_service
from app.packs.client_work.enquiries import NewClient, Progress, progress_of
from app.packs.client_work.invoices import invoice_text
from app.packs.client_work.leading import prepare_quote
from app.packs.client_work.models import Enquiry, JobPart, Quote, QuoteLine
from app.packs.client_work.quotes import PACK, get_quote, lines_of, too_old
from app.packs.client_work.schemas import (
    AnswerIn,
    AskedOut,
    BetweenIn,
    BetweenListOut,
    BetweenOut,
    ClientAnswerIn,
    ClientYesIn,
    EnquiryIn,
    EnquiryListOut,
    EnquiryOut,
    FollowUpDays,
    JobPartOut,
    MessageOut,
    OrderChangeIn,
    OrderOut,
    PersonOut,
    PieceOut,
    PieceOwnerIn,
    PiecesOut,
    PlanIn,
    PrepareQuoteIn,
    PriceItemChangeIn,
    PriceItemIn,
    PriceItemOut,
    PriceListOut,
    QuoteLineOut,
    QuoteOut,
    RepeatingBillIn,
    RepeatingBillOut,
    RepeatingBillsOut,
    SplitIn,
    SplitStartedOut,
    StuckOut,
    WhoOut,
)
from app.services.company.companies import get_company, today_in
from app.services.records import forms
from app.services.records.contacts import get_contact
from app.services.work import tasks

bp = Blueprint("client_work", __name__)
BASE = "/companies/<uuid:company_id>/client-work"
TAGS = ["Client work"]
# The tier of Kabir's questions, see catalog/agents/sales_manager.json
READS_WITH = "standard"

_ERRORS = {
    "HTTP_403": ErrorOut, "HTTP_404": ErrorOut, "HTTP_409": ErrorOut, "HTTP_422": ErrorOut,
}  # fmt: skip


def _actor() -> Actor:
    return Actor.for_user(current_user)


# --- Price list ---------------------------------------------------------------------------


@bp.get(f"{BASE}/price-list")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=PriceListOut, **_ERRORS), tags=TAGS)
def price_list(company_id):
    """What the company sells, and for how much. Also the lines that were put away."""
    return PriceListOut(
        currency=get_company(g.company_id).currency,
        items=[
            PriceItemOut.model_validate(item)
            for item in prices.price_list(g.company_id, also_archived=True)
        ],
    )


@bp.post(f"{BASE}/price-list")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=PriceItemIn, resp=Response(HTTP_201=PriceItemOut, **_ERRORS), tags=TAGS)
def add_price_item(company_id):
    body: PriceItemIn = request.context.json
    item = prices.add_price_item(g.company_id, **body.model_dump(), actor=_actor())
    return PriceItemOut.model_validate(item), 201


@bp.patch(f"{BASE}/price-list/<uuid:item_id>")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=PriceItemChangeIn, resp=Response(HTTP_200=PriceItemOut, **_ERRORS), tags=TAGS)
def change_price_item(company_id, item_id):
    """Change a line, put it away or bring it back. Quotes that exist keep their prices."""
    body: PriceItemChangeIn = request.context.json
    changes = body.model_dump(exclude_none=True)
    item = prices.change_price_item(g.company_id, item_id, **changes, actor=_actor())
    return PriceItemOut.model_validate(item)


# --- When to ask after a quote ------------------------------------------------------------


@bp.get(f"{BASE}/follow-up-days")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=FollowUpDays, **_ERRORS), tags=TAGS)
def follow_up_days(company_id):
    """After how many days without an answer the owner is asked to write to the client."""
    return FollowUpDays(days=following_up.days_of(g.company_id))


@bp.put(f"{BASE}/follow-up-days")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=FollowUpDays, resp=Response(HTTP_200=FollowUpDays, **_ERRORS), tags=TAGS)
def set_follow_up_days(company_id):
    body: FollowUpDays = request.context.json
    workflows.set_setting(
        g.company_id, following_up.WORKFLOW, following_up.SETTING, body.days, actor=_actor()
    )
    return FollowUpDays(days=following_up.days_of(g.company_id))


# --- Enquiries ----------------------------------------------------------------------------


@bp.get(f"{BASE}/enquiries")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(query=PageIn, resp=Response(HTTP_200=EnquiryListOut, **_ERRORS), tags=TAGS)
def list_enquiries(company_id):
    """Enquiries with their quote and their job, the newest first."""
    query: PageIn = request.context.query
    page = enquiries_service.list_enquiries(g.company_id, cursor=query.cursor, limit=query.limit)
    company = get_company(g.company_id)
    return EnquiryListOut(
        currency=company.currency,
        ai_reads=ai_may_read(company.id, READS_WITH),
        enquiries=_shown(company, page.items),
        next_cursor=page.next_cursor,
    )


@bp.post(f"{BASE}/enquiries")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(
    json=EnquiryIn,
    resp=Response(HTTP_200=EnquiryOut, HTTP_201=EnquiryOut, **_ERRORS),
    tags=TAGS,
)
def add_enquiry(company_id):
    """What a client wrote. The same ``request_id`` gives the enquiry that exists."""
    body: EnquiryIn = request.context.json
    if (body.contact_id is None) == (body.new_client is None):
        raise ValidationFailedError(
            "Say who the client is.", fields=[{"field": "client", "message": "Choose one."}]
        )
    client = body.contact_id or NewClient(**body.new_client.model_dump())
    enquiry, is_new = enquiries_service.add_enquiry(
        g.company_id, client=client, text=body.text, request_id=body.request_id, actor=_actor()
    )
    return _one(enquiry), 201 if is_new else 200


@bp.get("/companies/<uuid:company_id>/internal-orders")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(query=BetweenIn, resp=Response(HTTP_200=BetweenListOut, **_ERRORS), tags=TAGS)
def internal_orders(company_id):
    """Work one team asked of another, with who asked, for the rooms of the office (S45-12)."""
    query: BetweenIn = request.context.query
    rows = between_teams.between_teams(g.company_id, query.department_id)
    return BetweenListOut(
        orders=[
            BetweenOut(
                enquiry_id=row.enquiry_id,
                title=row.title,
                stage=row.stage,
                asked_on=row.asked_on,
                **_asked(row).model_dump(),
            )
            for row in rows
        ]
    )


def _asked(row: between_teams.Between) -> AskedOut:
    return AskedOut(
        for_team=WhoOut(**vars(row.for_team)),
        asked_by=WhoOut(**vars(row.asked_by)),
        by_owner=row.by_owner,
        known=row.known,
    )


@bp.get(f"{BASE}/enquiries/<uuid:enquiry_id>")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=EnquiryOut, **_ERRORS), tags=TAGS)
def get_enquiry(company_id, enquiry_id):
    return _one(enquiries_service.get_enquiry(g.company_id, enquiry_id))


@bp.post(f"{BASE}/enquiries/<uuid:enquiry_id>/quote")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(
    json=PrepareQuoteIn,
    resp=Response(HTTP_200=EnquiryOut, HTTP_201=EnquiryOut, **_ERRORS),
    tags=TAGS,
)
def prepare(company_id, enquiry_id):
    """Let the employees prepare a quote. The owner sees it before it counts."""
    body: PrepareQuoteIn = request.context.json
    lines = [line.model_dump() for line in body.lines] if body.lines else None
    _, is_new = prepare_quote(
        g.company_id, enquiry_id, lines=lines, payment_way=body.payment_way, actor=_actor()
    )
    enquiry = enquiries_service.get_enquiry(g.company_id, enquiry_id)
    return _one(enquiry), 201 if is_new else 200


# --- The order that Meera read, and the client's answers (S31-02) --------------------------


@bp.post(f"{BASE}/enquiries/<uuid:enquiry_id>/answers")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=ClientAnswerIn, resp=Response(HTTP_201=EnquiryOut, **_ERRORS), tags=TAGS)
def add_client_answer(company_id, enquiry_id):
    """What the client answered, pasted by the owner. The Receptionist reads it again."""
    body: ClientAnswerIn = request.context.json
    orders.add_client_answer(g.company_id, enquiry_id, body.text, actor=_actor())
    return _one(enquiries_service.get_enquiry(g.company_id, enquiry_id)), 201


@bp.post(f"{BASE}/enquiries/<uuid:enquiry_id>/questions-sent")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=EnquiryOut, **_ERRORS), tags=TAGS)
def questions_sent(company_id, enquiry_id):
    """The owner says that the questions were sent to the client. The app sends nothing."""
    orders.mark_questions_sent(g.company_id, enquiry_id, actor=_actor())
    return _one(enquiries_service.get_enquiry(g.company_id, enquiry_id))


@bp.put(f"{BASE}/enquiries/<uuid:enquiry_id>/order/<string:field>")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=OrderChangeIn, resp=Response(HTTP_200=EnquiryOut, **_ERRORS), tags=TAGS)
def change_order(company_id, enquiry_id, field):
    """The owner corrects one detail by hand. It counts at once."""
    body: OrderChangeIn = request.context.json
    order = orders.order_of(g.company_id, enquiry_id)
    form = forms.form_for(g.company_id, order.form_key) if order else None
    if order is None or form is None:
        raise NotFoundError("There is no order for this enquiry yet.", code="no_order")
    orders.change_value(
        g.company_id, enquiry_id, field, body.words, form=form, option=body.option, actor=_actor()
    )
    from app.packs.client_work.order_receiver import finish_if_complete

    finish_if_complete(g.company_id, enquiry_id, actor=_actor())
    return _one(enquiries_service.get_enquiry(g.company_id, enquiry_id))


# --- The client's answer, and the job -----------------------------------------------------


@bp.post(f"{BASE}/quotes/<uuid:quote_id>/answer")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=AnswerIn, resp=Response(HTTP_200=EnquiryOut, **_ERRORS), tags=TAGS)
def answer_quote(company_id, quote_id):
    """The client said yes or no. After a yes the first invoice is prepared."""
    body: AnswerIn = request.context.json
    quote = jobs.answer_quote(
        g.company_id, quote_id, body.answer, even_if_late=body.even_if_late, actor=_actor()
    )
    return _of_quote(quote.enquiry_id)


@bp.post(f"{BASE}/parts/<uuid:part_id>/done")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=EnquiryOut, **_ERRORS), tags=TAGS)
def part_done(company_id, part_id):
    """This part of the work is done, so its invoice is prepared today."""
    part = jobs.mark_part_done(g.company_id, part_id, actor=_actor())
    return _of_part(part)


@bp.post(f"{BASE}/parts/<uuid:part_id>/client-yes")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=ClientYesIn, resp=Response(HTTP_200=EnquiryOut, **_ERRORS), tags=TAGS)
def client_yes(company_id, part_id):
    """The client said yes to this part of the work; the owner writes it down."""
    body: ClientYesIn = request.context.json
    part = jobs.client_said_yes(
        g.company_id, part_id, actor=_actor(), user_id=current_user.id, on=body.on
    )
    return _of_part(part)


@bp.post(f"{BASE}/parts/<uuid:part_id>/invoice")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=EnquiryOut, **_ERRORS), tags=TAGS)
def invoice_again(company_id, part_id):
    """Prepare the invoice once more, for example after a no."""
    jobs.prepare_invoice(g.company_id, part_id, actor=_actor())
    return _of_part(jobs.get_part(g.company_id, part_id))


def _of_part(part: JobPart) -> EnquiryOut:
    return _of_quote(get_quote(g.company_id, part.quote_id).enquiry_id)


def _of_quote(enquiry_id: uuid.UUID) -> EnquiryOut:
    return _one(enquiries_service.get_enquiry(g.company_id, enquiry_id))


# --- What the page shows ------------------------------------------------------------------


def _one(enquiry: Enquiry) -> EnquiryOut:
    return _shown(get_company(g.company_id), [enquiry])[0]


def _shown(company: Company, enquiries: list[Enquiry]) -> list[EnquiryOut]:
    progress = progress_of(company.id, enquiries)
    quote_ids = [each.quote.id for each in progress.values() if each.quote]
    part_ids = [part.id for each in progress.values() for part in each.parts]
    page = _Page(
        company=company,
        clients={e.contact_id: get_contact(company.id, e.contact_id) for e in enquiries},
        lines=lines_of(company.id, quote_ids),
        orders=orders.orders_of(company.id, [each.id for each in enquiries]),
        messages={each.id: orders.messages_of(company.id, each.id) for each in enquiries},
        bills=jobs.bills_for(company.id, part_ids),
        between=between_teams.rows_for(company.id, enquiries),
        asked={
            part_id
            for part_id, found in jobs.invoice_tasks(company.id, part_ids).items()
            if any(task.status not in tasks.FINISHED for task in found)
        },
    )
    return [page.enquiry(enquiry, progress[enquiry.id]) for enquiry in enquiries]


class _Page:
    """Everything the shown enquiries need, read once."""

    def __init__(
        self,
        *,
        company: Company,
        clients: dict[uuid.UUID, Contact],
        lines: dict[uuid.UUID, list[QuoteLine]],
        bills: dict[uuid.UUID, dict],
        asked: set[uuid.UUID],
        orders: dict[uuid.UUID, Any],
        messages: dict[uuid.UUID, list[Any]],
        between: dict[uuid.UUID, between_teams.Between],
    ) -> None:
        self.orders, self.messages, self.between = orders, messages, between
        self.company, self.clients, self.lines = company, clients, lines
        self.bills, self.asked = bills, asked

    def enquiry(self, enquiry: Enquiry, progress: Progress) -> EnquiryOut:
        stuck = progress.stuck
        return EnquiryOut(
            id=enquiry.id,
            contact_id=enquiry.contact_id,
            client=self.clients[enquiry.contact_id].name,
            internal=enquiry.internal,
            asked=_asked(self.between[enquiry.id]) if enquiry.id in self.between else None,
            text=enquiry.text,
            received_on=enquiry.received_on,
            created_at=enquiry.created_at,
            stage=progress.stage,
            task_id=progress.task.id if progress.task else None,
            stuck=StuckOut(task_id=stuck.id, reason=stuck.status_reason) if stuck else None,
            quote=self._quote(progress.quote, progress.parts) if progress.quote else None,
            order=self._order(enquiry.id),
            messages=[
                MessageOut(id=each.id, by=each.by, text=each.text, written_on=each.written_on)
                for each in self.messages.get(enquiry.id, [])
            ],
        )

    def _order(self, enquiry_id: uuid.UUID) -> OrderOut | None:
        order = self.orders.get(enquiry_id)
        if order is None:
            return None
        form = forms.form_for(self.company.id, order.form_key)
        label = {each.key: each.label for each in form.fields} if form else {}
        sent = {each.text for each in self.messages.get(enquiry_id, []) if each.by == "business"}
        text = orders.questions_text(order)
        return OrderOut(
            state=order.state,
            form_key=order.form_key,
            form_version=order.form_version,
            details=[
                {"key": key, "label": label.get(key, key)} | each
                for key, each in order.details.items()
            ],
            missing=[{"key": key, "label": label.get(key, key)} for key in order.missing],
            questions=[{"key": key, "text": q} for key, q in order.questions.items()],
            questions_text=text,
            questions_sent=bool(text) and text in sent,
            for_the_owner=order.for_the_owner,
            reason=order.reason,
            language=order.language,
        )

    def _quote(self, quote: Quote, parts: tuple[JobPart, ...]) -> QuoteOut:
        to_do = [part.id for part in parts if part.done_on is None]
        next_id = to_do[0] if to_do and quote.status == "accepted" else None
        # A part cannot start before the client said yes to the one before
        first_open = next(
            (index for index, part in enumerate(parts) if part.done_on is None), len(parts)
        )
        waiting = first_open > 0 and parts[first_open - 1].client_ok_on is None
        if waiting:
            next_id = None
        return QuoteOut(
            id=quote.id,
            number=quote.number,
            status=quote.status,
            quoted_on=quote.quoted_on,
            valid_until=quote.valid_until,
            too_old=too_old(quote, today_in(self.company)),
            answered_on=quote.answered_on,
            discount_percent=quote.discount_percent,
            total_minor=quote.total_minor,
            payment_way=quote.payment_way,
            follow_up=(
                following_up.text_for(self.company, quote)
                if quote.status == "sent" and quote.followed_up_on
                else None
            ),
            letter=quote.letter,
            lines=[
                QuoteLineOut(
                    name=line.name,
                    unit=line.unit,
                    quantity=plain(line.quantity),
                    price_minor=line.price_minor,
                    total_minor=line_total_minor(line.quantity, line.price_minor),
                )
                for line in self.lines[quote.id]
            ],
            parts=[
                self._part(
                    quote,
                    part,
                    is_next=part.id == next_id,
                    waiting_for_client=(
                        quote.status == "accepted"
                        and part.done_on is not None
                        and part.client_ok_on is None
                        and part is not parts[-1]
                    ),
                )
                for part in parts
            ],
        )

    def _part(
        self, quote: Quote, part: JobPart, *, is_next: bool, waiting_for_client: bool = False
    ) -> JobPartOut:
        bill = self.bills.get(part.id, {})
        text = None
        if part.invoice_number:
            text = invoice_text(
                self.company,
                self.clients[quote.contact_id],
                quote,
                part,
                number=part.invoice_number,
                on=part.invoiced_on,
            )
        return JobPartOut(
            id=part.id,
            key=part.key,
            amount_minor=part.amount_minor,
            done_on=part.done_on,
            client_ok_on=part.client_ok_on,
            waits_for_client=waiting_for_client,
            is_next=is_next,
            invoice_number=part.invoice_number,
            invoiced_on=part.invoiced_on,
            invoice_text=text,
            invoice_asked=part.id in self.asked,
            bill_id=bill.get("bill_id"),
            open_minor=bill.get("open_minor"),
        )


# --- The pieces of a job ------------------------------------------------------------------


def _pieces_out(quote_id: uuid.UUID) -> PiecesOut:
    from app.services.company import posts

    found = pieces.pieces_of(g.company_id, quote_id)
    today = today_in(get_company(g.company_id))
    people = {each.id: each for each in pieces.team(g.company_id)}
    status = pieces.work_status(g.company_id, [p.task_id for p in found if p.task_id])
    holder = posts.holder_of(g.company_id, "product_manager")
    return PiecesOut(
        quote_id=quote_id,
        pieces=[
            PieceOut(
                id=piece.id,
                position=piece.position,
                title=piece.title,
                skill=piece.skill,
                days=piece.days,
                after_id=piece.after_id,
                status=piece.status,
                person_id=piece.person_id,
                person_name=people[piece.person_id].display_name
                if piece.person_id in people
                else None,
                starts_on=piece.starts_on,
                due_on=piece.due_on,
                source=piece.source,
                work_status=status.get(piece.task_id),
                task_id=piece.task_id,
                late=pieces.is_late(piece, status.get(piece.task_id), today),
            )
            for piece in found
        ],
        people=[
            PersonOut(id=each.id, name=each.display_name, title=each.title)
            for each in people.values()
        ],
        can_split=holder is not None and holder.kind == "ai",
    )


@bp.get(f"{BASE}/quotes/<uuid:quote_id>/pieces")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=PiecesOut, **_ERRORS), tags=TAGS)
def get_pieces(company_id, quote_id):
    """The plan of a job: its pieces, who does them and by when."""
    get_quote(g.company_id, quote_id)
    return _pieces_out(quote_id)


@bp.put(f"{BASE}/quotes/<uuid:quote_id>/pieces")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=PlanIn, resp=Response(HTTP_200=PiecesOut, **_ERRORS), tags=TAGS)
def write_pieces(company_id, quote_id):
    """The owner writes the pieces. Nobody gets work from this: it is only the plan."""
    body: PlanIn = request.context.json
    pieces.save_plan(
        g.company_id,
        quote_id,
        [
            pieces.Wanted(
                each.title, each.days, each.skill, each.after, "owner_words", each.person_id
            )
            for each in body.pieces
        ],
        created_by=f"user:{current_user.id}",
        actor=_actor(),
    )
    return _pieces_out(quote_id)


@bp.post(f"{BASE}/quotes/<uuid:quote_id>/pieces/split")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=SplitIn, resp=Response(HTTP_202=SplitStartedOut, **_ERRORS), tags=TAGS)
def split(company_id, quote_id):
    """Ask the product manager to propose the pieces. The plan is only read by the owner."""
    from app.packs.client_work import splitting

    body: SplitIn = request.context.json
    task, _ = splitting.ask_to_split(g.company_id, quote_id, body.words, actor=_actor())
    return SplitStartedOut(task_id=task.id), 202


@bp.post(f"{BASE}/quotes/<uuid:quote_id>/pieces/give")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=PiecesOut, **_ERRORS), tags=TAGS)
def give_pieces(company_id, quote_id):
    """ "Yes, give the work": the people get the work of the planned pieces."""
    pieces.give(g.company_id, quote_id, user_id=current_user.id)
    return _pieces_out(quote_id)


@bp.patch(f"{BASE}/quotes/<uuid:quote_id>/pieces/<uuid:piece_id>")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=PieceOwnerIn, resp=Response(HTTP_200=PiecesOut, **_ERRORS), tags=TAGS)
def choose_person(company_id, quote_id, piece_id):
    """Change who does a piece that is only planned."""
    body: PieceOwnerIn = request.context.json
    pieces.choose_person(g.company_id, quote_id, piece_id, body.person_id)
    return _pieces_out(quote_id)


# --- Bills that repeat every month (S20-06) -----------------------------------------------


def _repeating_out(bill) -> RepeatingBillOut:
    client = get_contact(g.company_id, bill.contact_id)
    return RepeatingBillOut(
        id=bill.id,
        contact_id=bill.contact_id,
        client=client.name,
        title=bill.title,
        amount_minor=bill.amount_minor,
        day_of_month=bill.day_of_month,
        starts_on=bill.starts_on,
        ends_on=bill.ends_on,
        paused=bill.paused,
        last_month=bill.last_month,
    )


@bp.get(f"{BASE}/repeating-bills")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=RepeatingBillsOut, **_ERRORS), tags=TAGS)
def list_repeating(company_id):
    found = repeating.list_bills(g.company_id)
    return RepeatingBillsOut(bills=[_repeating_out(each) for each in found])


@bp.post(f"{BASE}/repeating-bills")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(json=RepeatingBillIn, resp=Response(HTTP_201=RepeatingBillOut, **_ERRORS), tags=TAGS)
def add_repeating(company_id):
    body: RepeatingBillIn = request.context.json
    bill = repeating.add_bill(
        g.company_id,
        body.contact_id,
        title=body.title,
        amount_minor=body.amount_minor,
        day_of_month=body.day_of_month,
        starts_on=body.starts_on,
        actor=_actor(),
    )
    # The first month may be due already: prepare it now, not at the next tick
    repeating.make_due(g.company_id, today_in(get_company(g.company_id)))
    return _repeating_out(bill), 201


@bp.post(f"{BASE}/repeating-bills/<uuid:bill_id>/<what>")
@auth_required()
@company_access(role="owner")
@pack_required(PACK)
@spec.validate(resp=Response(HTTP_200=RepeatingBillOut, **_ERRORS), tags=TAGS)
def change_repeating(company_id, bill_id, what):
    """pause, resume or end."""
    if what not in ("pause", "resume", "end"):
        raise ValidationFailedError("Choose pause, resume or end.")
    if what == "end":
        bill = repeating.end(g.company_id, bill_id, actor=_actor())
    else:
        bill = repeating.pause(g.company_id, bill_id, paused=what == "pause", actor=_actor())
    return _repeating_out(bill)
