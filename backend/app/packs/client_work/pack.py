"""What the client work pack adds to the product (the pack contract, app/engine/packs.py)."""

from app.core.key_numbers import KeyNumber
from app.engine.packs import Pack
from app.packs.client_work import (
    api_delivery,  # noqa: F401  (the routes join the blueprint)
    compare,
    insights,
    looks,
)
from app.packs.client_work.api import bp
from app.packs.client_work.chatting import (
    delivery_line,
    open_job_room,
    order_line,
    support_line,
)
from app.packs.client_work.client_check import CLIENT_CHECK_KIND
from app.packs.client_work.datasets import DATASETS
from app.packs.client_work.deliveries import work_accepted
from app.packs.client_work.delivery_receivers import RECEIVERS as DELIVERY_RECEIVERS
from app.packs.client_work.drafting import WRITE_QUOTE_KIND
from app.packs.client_work.enquiries import make_internal_order
from app.packs.client_work.following_up import ask_after_quotes
from app.packs.client_work.health import READERS as HEALTH_READERS
from app.packs.client_work.invoices import INVOICE_KIND, SEND_INVOICE_ACTION
from app.packs.client_work.job_view import keep_ticks, view_of
from app.packs.client_work.jobs import notice_late_start_money
from app.packs.client_work.leading import QUOTE_KIND
from app.packs.client_work.morning_list import MORNING_LIST_KIND
from app.packs.client_work.order_receiver import RECEIVER as ORDER_RECEIVER
from app.packs.client_work.posts_material import finished_work
from app.packs.client_work.quotes import PACK as KEY
from app.packs.client_work.quotes import SEND_QUOTE_ACTION
from app.packs.client_work.reading import READ_ENQUIRY_KIND
from app.packs.client_work.repeating import make_due as make_repeating_bills
from app.packs.client_work.splitting import SPLIT_JOB_KIND
from app.packs.client_work.studio_receivers import RECEIVERS as STUDIO_RECEIVERS
from app.packs.client_work.support_receivers import RECEIVERS as SUPPORT_RECEIVERS
from app.packs.social.readers import register_material_reader

PACK = Pack(
    key=KEY,
    version=1,
    blueprints=(bp,),
    event_types=(
        "cw.enquiry_added",
        "cw.client_answered",
        "cw.quote_accepted",
        "cw.brief_written",
        "work.hand_in",
        "work.accept",
        "cw.job_ready",
        "cw.delivery_answered",
        "cw.client_wrote",
        "cw.support_sorted",
    ),
    receivers=(ORDER_RECEIVER, *STUDIO_RECEIVERS, *DELIVERY_RECEIVERS, *SUPPORT_RECEIVERS),
    work_views=(view_of,),
    work_ticks=(keep_ticks,),
    key_numbers=(
        KeyNumber(
            "open_enquiries", "Enquiries without a quote", "count", insights.open_enquiries, "sales"
        ),
        KeyNumber("running_jobs", "Running jobs", "count", insights.running_jobs, "service"),
    ),
    daily=(make_repeating_bills, ask_after_quotes),
    event_handlers={
        "ledger.entry_recorded": notice_late_start_money,
        "cw.quote_accepted": open_job_room,
        "cw.order_read": order_line,
        "cw.questions_sent": order_line,
        "cw.client_answered": order_line,
        "cw.delivery_drafted": delivery_line,
        "cw.message_sorted": support_line,
        "work.accept": work_accepted,
    },
    task_kinds=(
        READ_ENQUIRY_KIND,
        CLIENT_CHECK_KIND,
        WRITE_QUOTE_KIND,
        QUOTE_KIND,
        INVOICE_KIND,
        SPLIT_JOB_KIND,
        MORNING_LIST_KIND,
    ),
    actions=(SEND_QUOTE_ACTION, SEND_INVOICE_ACTION),
    insights=compare.INSIGHTS,
    looks=looks.LOOKS,
    urgent=looks.URGENT,
    subject_makers={"internal_order": make_internal_order},
    datasets=DATASETS,
    health=HEALTH_READERS,
)

# Finished work for the social media team's plan (S46-04): read only for a company with the pack
register_material_reader(KEY, finished_work)
