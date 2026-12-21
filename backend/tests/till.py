"""Sales on credit for tests: who owes what, since when, and one employee for the work."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from app.core.history import Actor
from app.engine.catalog.employee_spec import EmployeeSpecDoc
from app.engine.execution import execute_task
from app.extensions import db
from app.models.company import Company
from app.models.contact import Contact
from app.models.org import Member
from app.models.work import Task
from app.models.workforce import EmployeeSpec
from app.services.company.job_offers import hiring_data
from app.services.company.specs import install_spec
from app.services.records import ledger
from app.services.records.contacts import create_contact
from app.services.work.tasks import create_task

USER = Actor(kind="user", id="1")
TODAY = date(2026, 12, 13)


class Till:
    def __init__(self, company_id: uuid.UUID, *, member: str = "sales_manager") -> None:
        self.company_id = company_id
        self.member_key = member
        self.people: dict[str, uuid.UUID] = {}

    @property
    def company(self) -> Company:
        return db.session.get_one(Company, self.company_id)

    def person(self, name: str, kind: str = "customer", **attributes) -> Contact:
        if name not in self.people:
            contact = create_contact(self.company_id, kind=kind, name=name, actor=USER)
            self.people[name] = contact.id
        contact = db.session.get_one(Contact, self.people[name])
        if attributes:
            contact.attributes = contact.attributes | attributes
            db.session.flush()
        return contact

    def owes(self, name: str, amount_minor: int, *, days_ago: int, kind: str = "customer"):
        return ledger.record_receivable(
            self.company_id,
            amount_minor,
            contact_id=self.person(name, kind).id,
            category="sales",
            on=TODAY - timedelta(days=days_ago),
            description="Sale",
            actor=USER,
        )

    def pays(self, entry, amount_minor: int, *, days_ago: int = 0) -> None:
        ledger.receive_payment(
            self.company_id,
            entry.id,
            amount_minor,
            on=TODAY - timedelta(days=days_ago),
            description="Paid",
            actor=USER,
        )

    def hire(self, *offers: str) -> Member:
        """Give an employee of the template exactly this hireable work."""
        wanted = [offer for offer in hiring_data().offers if offer.key in offers]
        spec = EmployeeSpecDoc(
            role="clerk",
            version=1,
            mission=wanted[0].purpose,
            responsibilities=[line for offer in wanted for line in offer.responsibilities],
            tools=[tool for offer in wanted for tool in offer.tools],
            task_types=[offer.task_type for offer in wanted],
        )
        member = self.member()
        member.current_spec_id = None
        db.session.flush()
        db.session.query(EmployeeSpec).filter_by(member_id=member.id).delete()
        install_spec(self.company, member, spec, actor=USER, data_origin="system")
        return member

    def member(self) -> Member:
        query = db.select(Member).filter_by(company_id=self.company_id, role_key=self.member_key)
        return db.session.scalars(query).one()

    def work(self, kind: str) -> Task:
        task, _ = create_task(
            self.company_id, type=kind, title="Work", member=self.member(), actor=USER
        )
        execute_task(task.id)
        return db.session.get_one(Task, task.id, populate_existing=True)
