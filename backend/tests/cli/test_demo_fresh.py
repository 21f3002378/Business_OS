"""S21-02: ``flask demo-fresh`` makes the same three samples twice and never touches a real one."""

from sqlalchemy import select

from app.cli.demo import demo_fresh_command
from app.core.history import Actor
from app.extensions import db
from app.models.company import Company, Membership
from app.services.company.companies import create_company


def run(app, *args):
    return app.test_cli_runner().invoke(demo_fresh_command, list(args))


def open_samples(user_id):
    db.session.expire_all()
    return list(
        db.session.scalars(
            select(Company.name)
            .join(Membership, Membership.company_id == Company.id)
            .where(Membership.user_id == user_id, Company.is_sample, Company.archived_at.is_(None))
        )
    )


def test_twice_in_a_row_gives_the_same_set_and_a_real_company_is_untouched(app, owner_id):
    with app.app_context():
        from conftest import OWNER_EMAIL as EMAIL

        real = create_company(
            owner_id=owner_id,
            name="Real Co",
            template_key="generic_business",
            is_sample=False,
            actor=Actor.system(),
        ).id

        first = run(app, EMAIL)
        assert first.exit_code == 0, first.output
        names = sorted(open_samples(owner_id))
        assert len(names) == 3

        second = run(app, EMAIL)
        assert second.exit_code == 0, second.output
        again = open_samples(owner_id)
        assert len(again) == 3
        assert sorted(n.split(",")[0] for n in again) == sorted(n.split(",")[0] for n in names)
        assert db.session.get(Company, real).archived_at is None
        assert "password" not in first.output.lower()


def test_an_unknown_login_without_a_password_is_refused(app):
    result = run(app, "nobody@example.com")
    assert result.exit_code != 0
    assert "No login" in result.output


def test_the_software_sample_looks_like_a_software_firm(app, owner_id):
    from app.models.contact import Contact
    from app.models.ledger import LedgerEntry
    from app.models.org import Member
    from app.packs.client_work.models import Enquiry
    from app.packs.client_work.prices import price_list

    with app.app_context():
        from conftest import OWNER_EMAIL as EMAIL

        assert run(app, EMAIL).exit_code == 0
        company = db.session.scalars(
            select(Company).where(Company.name.like("Pixel Forge%"), Company.archived_at.is_(None))
        ).one()
        members = db.session.scalars(select(Member).where(Member.company_id == company.id)).all()
        kinds = {each.role_key: each.kind for each in members}
        assert kinds["product_manager"] == kinds["scrum_master"] == "ai"
        for post in ("frontend_developer", "backend_developer", "tester", "code_reviewer"):
            assert kinds[post] == "human"

        items = [each.name for each in price_list(company.id)]
        assert "Mobile app, first version" in items

        clients = set(
            db.session.scalars(select(Enquiry.contact_id).where(Enquiry.company_id == company.id))
        )
        billed = set(
            db.session.scalars(
                select(LedgerEntry.contact_id).where(
                    LedgerEntry.company_id == company.id, LedgerEntry.kind == "receivable"
                )
            )
        )
        assert billed and billed <= clients

        contacts = db.session.scalars(select(Contact.name).where(Contact.company_id == company.id))
        words = [*items, *contacts, *(f"{m.display_name} {m.title}" for m in members)]
        text = " ".join(words).lower()
        for word in ("candle", "wax", "wick", "fragrance"):
            assert word not in text


def test_the_samples_have_lines_in_their_chat_from_saved_events(app, owner_id):
    from app.models.chat import ChatMessage
    from app.models.history import Event
    from app.services.talk import chat

    with app.app_context():
        from conftest import OWNER_EMAIL as EMAIL

        assert run(app, EMAIL).exit_code == 0
        company = db.session.scalars(
            select(Company).where(Company.name.like("Sharma%"), Company.archived_at.is_(None))
        ).one()
        lines = db.session.scalars(
            select(ChatMessage).where(ChatMessage.company_id == company.id)
        ).all()
        assert lines
        events = {
            f"sample:{each.id}": each
            for each in db.session.scalars(select(Event).where(Event.company_id == company.id))
        }
        for line in lines:
            event = events[line.dedupe_key]
            assert line.created_at == event.occurred_at
            assert line.text == chat.SAMPLE_LINES[event.type]
        assert chat.lines_from_saved_events(company.id) == 0


def test_the_studio_template_makes_one_studio_twice_and_leaves_a_real_company(app, owner_id):
    """S34-03: ``demo-fresh --template studio`` puts the old samples away and makes the studio."""
    with app.app_context():
        from conftest import OWNER_EMAIL as EMAIL

        real = create_company(
            owner_id=owner_id,
            name="Real Co",
            template_key="generic_business",
            is_sample=False,
            actor=Actor.system(),
        ).id
        for _ in range(2):
            made = run(app, EMAIL, "--template", "studio")
            assert made.exit_code == 0, made.output
            assert open_samples(owner_id) == ["Frame Forward Studio (sample)"]
        assert db.session.get(Company, real).archived_at is None
