"""S21-02: ``flask demo-fresh`` makes the same three samples twice and never touches a real one."""

from sqlalchemy import select

from app.cli.demo import demo_fresh_command
from app.core.history import Actor
from app.extensions import db
from app.models.company import Company, Membership
from app.services.companies import create_company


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
