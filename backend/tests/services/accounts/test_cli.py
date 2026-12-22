"""S1-09: flask --app wsgi create-user EMAIL and seed-sample EMAIL."""

from sqlalchemy import select

from app.extensions import db
from app.models import Company, Membership
from app.services.accounts.users import get_user_by_email
from conftest import PASSWORD


def test_create_user_then_seed_a_sample_company(app, clean_db):
    runner = app.test_cli_runner()

    created = runner.invoke(args=["create-user", "cli@example.com", "--password", PASSWORD])
    assert created.exit_code == 0, created.output
    assert "Created user cli@example.com" in created.output

    seeded = runner.invoke(args=["seed-sample", "cli@example.com"])
    assert seeded.exit_code == 0, seeded.output
    assert "Sitara Candles (sample)" in seeded.output
    assert "6 departments, 6 members" in seeded.output

    with app.app_context():
        user = get_user_by_email("cli@example.com")
        company = db.session.scalar(select(Company))
        membership = db.session.scalar(select(Membership))
        assert company.is_sample is True
        assert (membership.user_id, membership.role) == (user.id, "owner")
        db.session.remove()


def test_seed_sample_can_use_another_template_and_name(app, clean_db):
    runner = app.test_cli_runner()
    runner.invoke(args=["create-user", "cli@example.com", "--password", PASSWORD])

    seeded = runner.invoke(
        args=["seed-sample", "cli@example.com", "--template", "generic_business", "--name", "Demo"]
    )

    assert seeded.exit_code == 0, seeded.output
    assert "'Demo'" in seeded.output
    assert "4 departments, 4 members" in seeded.output


def test_create_user_refuses_a_short_password(app, clean_db):
    result = app.test_cli_runner().invoke(
        args=["create-user", "cli@example.com", "--password", "short"]
    )

    assert result.exit_code != 0
    assert "at least 10 characters" in result.output


def test_create_user_refuses_an_invalid_email(app, clean_db):
    result = app.test_cli_runner().invoke(
        args=["create-user", "not-an-email", "--password", PASSWORD]
    )

    assert result.exit_code != 0
    assert "email address does not look valid" in result.output


def test_create_user_refuses_a_duplicate(app, clean_db):
    runner = app.test_cli_runner()
    runner.invoke(args=["create-user", "cli@example.com", "--password", PASSWORD])

    result = runner.invoke(args=["create-user", "CLI@example.com", "--password", PASSWORD])

    assert result.exit_code != 0
    assert "already exists" in result.output


def test_seed_sample_needs_an_existing_user(app, clean_db):
    result = app.test_cli_runner().invoke(args=["seed-sample", "nobody@example.com"])

    assert result.exit_code != 0
    assert "create-user nobody@example.com" in result.output


def test_seed_sample_refuses_an_unknown_template(app, clean_db):
    runner = app.test_cli_runner()
    runner.invoke(args=["create-user", "cli@example.com", "--password", PASSWORD])

    result = runner.invoke(args=["seed-sample", "cli@example.com", "--template", "space_mining"])

    assert result.exit_code != 0
    assert "no company template" in result.output.lower()
